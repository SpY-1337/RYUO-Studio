import copy
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
LABEL = b"u:object_r:system_file:s0\0".hex()
APK_HASH = "9be91cb657e03f258f9019c411e4470d3024d4afe67c9beb30f4913cfd4cf989"
NEW_DIRECTORY = "/app/RyuoPinMonitor"
NEW_APK = NEW_DIRECTORY + "/RyuoPinMonitor.apk"


def entry(kind, inode, mode, **extra):
    return dict(kind=kind, inode=inode, mode=mode, uid=0, gid=0,
                xattrs={"security.selinux": LABEL}, **extra)


def baseline():
    return {"geometry": {"uuid": "test-uuid", "blocks": 4819, "blockSize": 4096},
            "coverage": {"complete": True, "entries": 4},
            "entries": {"/": entry("dir", 2, 0o40755),
                        "/app": entry("dir", 12, 0o40755),
                        "/app/Stock": entry("dir", 13, 0o40755),
                        "/app/Stock/Stock.apk": entry("file", 14, 0o100644, size=3, sha256="old-content")}}


def candidate():
    result = copy.deepcopy(baseline())
    result["entries"][NEW_DIRECTORY] = entry("dir", 290, 0o40755)
    result["entries"][NEW_APK] = entry("file", 291, 0o100644, size=52111, sha256=APK_HASH)
    result["coverage"]["entries"] = 6
    return result


class FirmwareTests(unittest.TestCase):
    def setUp(self):
        try:
            self.subject = importlib.import_module("firmware.build_product")
        except ImportError:
            self.fail("Offline firmware builder is not implemented")
        self.scratch = ROOT / "run" / "firmware-tests"
        self.scratch.mkdir(parents=True, exist_ok=True)
        self.directory = Path(tempfile.mkdtemp(prefix="case-", dir=self.scratch))

    def test_validates_real_file_hash_and_size(self):
        path = self.directory / "input.img"
        path.write_bytes(b"preserved firmware input")
        expected = hashlib.sha256(path.read_bytes()).hexdigest()
        result = self.subject.validate_file(path, expected)
        self.assertEqual(result["sha256"], expected)
        self.assertEqual(result["bytes"], 24)

    def test_wrong_or_missing_input_is_rejected(self):
        path = self.directory / "input.img"
        path.write_bytes(b"wrong input")
        for target in (path, self.directory / "absent.img"):
            with self.subTest(target=target), self.assertRaises(self.subject.BuildError):
                self.subject.validate_file(target, "0" * 64)

    def file_symlink(self, target, name):
        link = self.directory / name
        try:
            link.symlink_to(target)
        except OSError as error:
            self.skipTest(f"Host cannot create a real file symlink: {error}")
        return link

    def test_build_rejects_original_stock_symlink_before_resolving(self):
        stock, apk, output, tools, pins = self.fault_build("stock-symlink")
        alias = self.file_symlink(stock, "stock-alias.img")
        with mock.patch.multiple(self.subject, **pins, create=True):
            with self.assertRaisesRegex(self.subject.BuildError, "regular, non-symlink"):
                self.subject.build_candidate(alias, apk, output, tools)
        self.assertFalse(output.exists())

    def test_build_rejects_original_apk_symlink_before_resolving(self):
        stock, apk, output, tools, pins = self.fault_build("apk-symlink")
        alias = self.file_symlink(apk, "app-alias.apk")
        with mock.patch.multiple(self.subject, **pins, create=True):
            with self.assertRaisesRegex(self.subject.BuildError, "regular, non-symlink"):
                self.subject.build_candidate(stock, alias, output, tools)
        self.assertFalse(output.exists())

    def test_inventory_rejects_original_image_symlink_before_resolving(self):
        image = self.directory / "source.img"
        image.write_bytes(b"preserve source")
        alias = self.file_symlink(image, "image-alias.img")
        with mock.patch.object(self.subject, "ImageTools") as tools:
            tools.return_value.debugfs.side_effect = self.subject.BuildError("Aliased input reached filesystem tools")
            with self.assertRaisesRegex(self.subject.BuildError, "regular, non-symlink"):
                self.subject.inventory_native(alias, self.directory / "scratch")
        tools.assert_not_called()

    def test_inventory_bridge_rejects_file_symlink_before_path_translation(self):
        image = self.directory / "source.img"
        image.write_bytes(b"preserve source")
        alias = self.file_symlink(image, "image-alias.img")
        tools = self.subject.ImageTools(self.directory / "bridge")
        with mock.patch.object(tools, "run", side_effect=self.subject.BuildError("Aliased input reached bridge")):
            with self.assertRaisesRegex(self.subject.BuildError, "regular, non-symlink"):
                tools.inventory(alias, self.directory / "scratch", self.directory / "inventory.json")

    def test_existing_output_is_never_replaced(self):
        output = self.directory / "candidate"
        output.mkdir()
        marker = output / "keep.txt"
        marker.write_text("preserve")
        with self.assertRaises(self.subject.BuildError):
            self.subject.prepare_output(output)
        self.assertEqual(marker.read_text(), "preserve")

    def test_write_target_guard_rejects_stock_input(self):
        stock = self.directory / "stock.img"
        allowed = self.directory / "candidate.img"
        stock.write_bytes(b"stock")
        allowed.write_bytes(b"copy")
        with self.assertRaises(self.subject.BuildError):
            self.subject.require_write_target(stock, allowed)
        self.subject.require_write_target(allowed, allowed)

    def test_rejects_unsafe_filesystem_paths(self):
        for path in ("relative", "/app/../other", '/app/a"', "/app/a\nwrite bad", "/app/a\0b", "/app/a\\b"):
            with self.subTest(path=path), self.assertRaises(self.subject.BuildError):
                self.subject.safe_image_path(path)
        self.assertEqual(self.subject.safe_image_path(NEW_APK), NEW_APK)

    def test_debugfs_zero_exit_does_not_hide_errors(self):
        self.subject.check_debugfs_result(0, "debugfs 1.47.0 (5-Feb-2023)\n")
        with self.assertRaises(self.subject.BuildError):
            self.subject.check_debugfs_result(0, "debugfs 1.47.0\nwrite: Could not allocate block\n")
        with self.assertRaises(self.subject.BuildError):
            self.subject.check_debugfs_result(1, "debugfs 1.47.0\n")

    def test_parses_directory_and_regular_file_modes(self):
        rows = self.subject.parse_listing("/12/040755/0/0/.//\n/2/040755/0/0/..//\n/42/100644/0/0/Test APK.apk/29064/\n")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0], {"name": "Test APK.apk", "inode": 42, "mode": 0o100644,
                                   "uid": 0, "gid": 0, "size": 29064, "kind": "file"})

    def test_malformed_directory_listing_fails_closed(self):
        with self.assertRaises(self.subject.BuildError):
            self.subject.parse_listing("unexpected unparsed filesystem row\n")

    def test_only_canonical_unused_directory_slots_are_ignored(self):
        try:
            rows = self.subject.parse_listing("/0/000000/0/0//0/\n/42/100644/0/0/Real.apk/3/\n")
        except self.subject.BuildError as error:
            self.fail(f"Canonical unused directory slot should be ignored: {error}")
        self.assertEqual([row["name"] for row in rows], ["Real.apk"])
        with self.assertRaises(self.subject.BuildError):
            self.subject.parse_listing("/0/100644/0/0/Unexpected.apk/3/\n")

    def test_exact_two_additions_preserve_complete_baseline(self):
        result = self.subject.compare_inventory(baseline(), candidate())
        self.assertTrue(result["ok"])
        self.assertEqual(result["preservedEntries"], 4)
        self.assertEqual(set(result["addedPaths"]), {NEW_DIRECTORY, NEW_APK})

    def test_flat_layout_preserves_stock_and_requires_exact_single_apk(self):
        after = copy.deepcopy(baseline())
        path = "/app/RyuoPinMonitor.apk"
        after["entries"][path] = entry("file", 291, 0o100644, size=52111, sha256=APK_HASH)
        after["coverage"]["entries"] = 5
        result = self.subject.compare_inventory(baseline(), after, flat_app=True)
        self.assertEqual(result["addedPaths"], [path])
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(baseline(), after)
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(baseline(), candidate(), flat_app=True)
        for changed, value in (("sha256", "wrong"), ("size", 1), ("uid", 1000), ("xattrs", {})):
            corrupt = copy.deepcopy(after)
            corrupt["entries"][path][changed] = value
            with self.subTest(changed=changed), self.assertRaises(self.subject.BuildError):
                self.subject.compare_inventory(baseline(), corrupt, flat_app=True)
        after["entries"]["/app/Stock/Stock.apk"]["sha256"] = "changed"
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(baseline(), after, flat_app=True)

    def test_partial_or_inconsistent_inventory_cannot_claim_preservation(self):
        for coverage in ({"complete": False, "entries": 4}, {"complete": True, "entries": 3}, {}):
            before = baseline()
            before["coverage"] = coverage
            with self.subTest(coverage=coverage), self.assertRaises(self.subject.BuildError):
                self.subject.compare_inventory(before, candidate())

    def test_changed_existing_content_is_rejected(self):
        after = candidate()
        after["entries"]["/app/Stock/Stock.apk"]["sha256"] = "corrupted"
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(baseline(), after)

    def test_missing_existing_entry_is_rejected(self):
        after = candidate()
        del after["entries"]["/app/Stock/Stock.apk"]
        after["coverage"]["entries"] = len(after["entries"])
        with self.assertRaisesRegex(self.subject.BuildError, "Unexpected tree changes"):
            self.subject.compare_inventory(baseline(), after)

    def test_existing_ownership_mode_or_xattr_change_is_rejected(self):
        for key, value in (("uid", 1000), ("mode", 0o100777), ("xattrs", {})):
            after = candidate()
            after["entries"]["/app/Stock/Stock.apk"][key] = value
            with self.subTest(key=key), self.assertRaises(self.subject.BuildError):
                self.subject.compare_inventory(baseline(), after)

    def test_unauthorized_addition_is_rejected(self):
        after = candidate()
        after["entries"]["/priv-app/Unexpected.apk"] = entry("file", 292, 0o100644, size=1, sha256="x")
        after["coverage"]["entries"] = len(after["entries"])
        with self.assertRaisesRegex(self.subject.BuildError, "Unexpected tree changes"):
            self.subject.compare_inventory(baseline(), after)

    def test_new_apk_wrong_label_permissions_or_bytes_is_rejected(self):
        for key, value in (("xattrs", {}), ("mode", 0o100777), ("uid", 1000), ("sha256", "different"), ("size", 1)):
            after = candidate()
            after["entries"][NEW_APK][key] = value
            with self.subTest(key=key), self.assertRaises(self.subject.BuildError):
                self.subject.compare_inventory(baseline(), after)

    def test_filesystem_geometry_change_is_rejected(self):
        after = candidate()
        after["geometry"]["uuid"] = "changed"
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(baseline(), after)

    def test_symlink_target_change_is_rejected(self):
        before = baseline()
        before["entries"]["/config"] = entry("symlink", 15, 0o120777, target="/etc/original")
        before["coverage"]["entries"] = 5
        after = candidate()
        after["entries"]["/config"] = entry("symlink", 15, 0o120777, target="/etc/changed")
        after["coverage"]["entries"] = 7
        with self.assertRaises(self.subject.BuildError):
            self.subject.compare_inventory(before, after)

    def test_json_output_never_overwrites_an_existing_file(self):
        output = self.directory / "stock.img"
        output.write_bytes(b"preserve existing image")
        with self.assertRaises(FileExistsError):
            self.subject.write_json(output, {"must": "not replace image"})
        self.assertEqual(output.read_bytes(), b"preserve existing image")

    def test_inventory_worker_rejects_input_as_output_before_scanning(self):
        image = self.directory / "stock.img"
        image.write_bytes(b"preserve image")
        argv = ["build_product.py", "_inventory", str(image), str(self.directory / "scratch"), str(image)]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(self.subject, "inventory_native", return_value=baseline()) as scan:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = self.subject.main()
        self.assertEqual(code, 1)
        self.assertEqual(image.read_bytes(), b"preserve image")
        scan.assert_not_called()

    def test_inventory_requires_a_fresh_scratch_directory(self):
        image = self.directory / "stock.img"
        image.write_bytes(b"image")
        scratch = self.directory / "scratch"
        scratch.mkdir()
        with mock.patch.object(self.subject, "ImageTools") as tools:
            with self.assertRaises(self.subject.BuildError):
                self.subject.inventory_native(image, scratch)
        tools.assert_not_called()

    def test_zero_free_blocks_or_inodes_are_rejected(self):
        for blocks, inodes in ((0, 13), (7, 0), (-1, 13), (7, True)):
            inventory = baseline()
            inventory["geometry"]["inodes"] = 304
            inventory["freeSpace"] = {"blocks": blocks, "inodes": inodes}
            with self.subTest(blocks=blocks, inodes=inodes), self.assertRaises(self.subject.BuildError):
                self.subject.validate_free_space(inventory)

    def test_explicit_readonly_allows_full_blocks_but_never_exhausted_inodes(self):
        inventory = baseline()
        inventory["geometry"]["inodes"] = 304
        inventory["freeSpace"] = {"blocks": 0, "inodes": 13}
        self.subject.validate_free_space(inventory, allow_full_readonly=True)
        for blocks, inodes in ((-1, 13), (0, 0), (0, True), (True, 13)):
            inventory["freeSpace"] = {"blocks": blocks, "inodes": inodes}
            with self.subTest(blocks=blocks, inodes=inodes), self.assertRaises(self.subject.BuildError):
                self.subject.validate_free_space(inventory, allow_full_readonly=True)
        inventory["freeSpace"] = {"blocks": 0, "inodes": 13}
        with self.assertRaises(self.subject.BuildError):
            self.subject.validate_free_space(inventory, allow_full_readonly=1)

    def test_identically_omitted_paths_or_attributes_fail_the_pinned_baseline(self):
        original = baseline()
        digest = hashlib.sha256(json.dumps(original["entries"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        with mock.patch.multiple(self.subject, STOCK_ENTRY_COUNT=4, STOCK_ENTRIES_SHA256=digest, create=True):
            self.subject.validate_stock_inventory(original)
            for omission in ("path", "xattr"):
                before, after = baseline(), candidate()
                if omission == "path":
                    del before["entries"]["/app/Stock/Stock.apk"]
                    del after["entries"]["/app/Stock/Stock.apk"]
                else:
                    before["entries"]["/app/Stock/Stock.apk"]["xattrs"] = {}
                    after["entries"]["/app/Stock/Stock.apk"]["xattrs"] = {}
                before["coverage"]["entries"] = len(before["entries"])
                after["coverage"]["entries"] = len(after["entries"])
                self.assertTrue(self.subject.compare_inventory(before, after)["ok"])
                with self.subTest(omission=omission), self.assertRaises(self.subject.BuildError):
                    self.subject.validate_stock_inventory(before)

    def fault_build(self, name):
        """Use real host files with an injected filesystem-tool boundary."""
        stock, apk = self.directory / f"{name}-stock.img", self.directory / f"{name}-app.apk"
        stock.write_bytes(b"fixed stock bytes")
        apk.write_bytes(b"fixed APK bytes")
        output = self.directory / name
        before, after = baseline(), candidate()
        shape = dict(uuid=self.subject.STOCK_UUID, label="product", mountedOn="/product", blocks=4819,
                     blockSize=4096, inodes=304, features="test")
        before["geometry"], after["geometry"] = shape.copy(), shape.copy()
        before["freeSpace"], after["freeSpace"] = {"blocks": 15, "inodes": 15}, {"blocks": 7, "inodes": 13}
        apk_hash = hashlib.sha256(apk.read_bytes()).hexdigest()
        after["entries"][NEW_APK].update(size=apk.stat().st_size, sha256=apk_hash)
        subject = self.subject

        class FaultTools:
            version_code = 0
            version_error = None
            on_version = None

            def inventory(self, image, directory, target):
                value = copy.deepcopy(before if Path(image).name == "stock-product.img" else after)
                subject.write_json(target, value)
                return value

            def batch(self, *args, **kwargs):
                pass

            def path(self, path):
                return str(path)

            def run(self, arguments):
                if arguments[-1] == "-V":
                    if self.on_version:
                        self.on_version()
                    if self.version_error:
                        raise self.version_error
                    return type("Result", (), dict(returncode=self.version_code, stdout="", stderr="debugfs test"))()
                return type("Result", (), dict(returncode=0, stdout="filesystem clean", stderr=""))()

        pins = dict(STOCK_HASH=hashlib.sha256(stock.read_bytes()).hexdigest(), APK_HASH=apk_hash,
                    STOCK_BYTES=stock.stat().st_size, APK_BYTES=apk.stat().st_size, STOCK_ENTRY_COUNT=4,
                    STOCK_ENTRIES_SHA256=hashlib.sha256(json.dumps(before["entries"], sort_keys=True,
                                                                 separators=(",", ":")).encode()).hexdigest())
        return stock, apk, output, FaultTools(), pins

    def test_final_tool_failure_never_publishes_an_image_or_success_manifest(self):
        for failure in ("exit", "exception"):
            stock, apk, output, tools, pins = self.fault_build(failure)
            if failure == "exit":
                tools.version_code = 5
            else:
                tools.version_error = self.subject.BuildError("version command failed")
            with mock.patch.multiple(self.subject, **pins, create=True):
                with self.subTest(failure=failure), self.assertRaises(self.subject.BuildError):
                    self.subject.build_candidate(stock, apk, output, tools)
            self.assertFalse((output / "product-ryuo-pinmon.img").exists())
            self.assertFalse((output / "manifest.json").exists())

    def test_manifest_write_failure_happens_before_publication(self):
        stock, apk, output, tools, pins = self.fault_build("manifest-failure")
        write_json = self.subject.write_json

        def write_with_failure(path, value):
            if Path(path).name == "manifest.json":
                raise OSError("simulated full output disk")
            return write_json(path, value)

        with mock.patch.multiple(self.subject, **pins, create=True), mock.patch.object(self.subject, "write_json", side_effect=write_with_failure):
            with self.assertRaises(OSError):
                self.subject.build_candidate(stock, apk, output, tools)
        self.assertFalse((output / "product-ryuo-pinmon.img").exists())
        self.assertFalse((output / "manifest.json").exists())

    def test_publication_collision_keeps_the_existing_image(self):
        stock, apk, output, tools, pins = self.fault_build("collision")
        destination = output / "product-ryuo-pinmon.img"
        tools.on_version = lambda: destination.write_bytes(b"preserve competing output")
        with mock.patch.multiple(self.subject, **pins, create=True):
            with self.assertRaises(self.subject.BuildError):
                self.subject.build_candidate(stock, apk, output, tools)
        self.assertEqual(destination.read_bytes(), b"preserve competing output")
        self.assertFalse((output / "manifest.json").exists())

    def test_failed_image_publication_removes_the_staged_success_manifest(self):
        stock, apk, output, tools, pins = self.fault_build("publication-failure")
        link = os.link

        def fail_image_link(source, target):
            if Path(target).name == "product-ryuo-pinmon.img":
                raise PermissionError("simulated publication denial")
            return link(source, target)

        with mock.patch.multiple(self.subject, **pins, create=True), mock.patch.object(os, "link", side_effect=fail_image_link):
            with self.assertRaises(self.subject.BuildError):
                self.subject.build_candidate(stock, apk, output, tools)
        self.assertFalse((output / "product-ryuo-pinmon.img").exists())
        self.assertFalse((output / "manifest.json").exists())

    def test_post_publication_scratch_cleanup_failure_reports_success_with_warning(self):
        stock, apk, output, tools, pins = self.fault_build("cleanup-warning")
        errors = io.StringIO()
        with mock.patch.multiple(self.subject, **pins, create=True), mock.patch.object(self.subject.shutil, "rmtree", side_effect=OSError("scratch busy")):
            with redirect_stderr(errors):
                result = self.subject.build_candidate(stock, apk, output, tools)
        self.assertEqual(result["deploymentStatus"], "OFFLINE_UNFLASHED_CANDIDATE")
        self.assertTrue((output / "product-ryuo-pinmon.img").exists())
        self.assertTrue((output / "manifest.json").exists())
        self.assertIn("scratch cleanup", errors.getvalue().lower())

    @unittest.skipUnless(os.environ.get("PINMON_FIRMWARE_INTEGRATION") == "1", "Real stock image integration is opt-in")
    def test_real_stock_candidate_passes_complete_audit(self):
        result = self.subject.build_candidate(Path(os.environ["PINMON_STOCK_PRODUCT"]),
                                              Path(os.environ["PINMON_DASHBOARD_APK"]),
                                              self.directory / "integration")
        self.assertTrue(result["preservation"]["ok"])
        self.assertEqual(result["apk"]["sha256"], APK_HASH)
        self.assertEqual(result["candidate"]["bytes"], 19738624)
        self.assertEqual(result["deploymentStatus"], "OFFLINE_UNFLASHED_CANDIDATE")


if __name__ == "__main__":
    unittest.main()
