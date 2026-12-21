"""Build and audit an offline cm16 product image; contains no device commands."""
import argparse
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys

STOCK_HASH = "5bf01f21125e8fd75f3dc456967fcf966a9481cbc0bd5c085a785d2d67997ee4"
APK_HASH = "9be91cb657e03f258f9019c411e4470d3024d4afe67c9beb30f4913cfd4cf989"
STOCK_BYTES = 19738624
APK_BYTES = 52111
STOCK_UUID = "a0939b2a-b9e3-5a5f-8ab7-e41934f48801"
STOCK_ENTRY_COUNT = 280
STOCK_ENTRIES_SHA256 = "37c1c2a313f9aa68022d9da3b9fc80e38ff3547b8dc8630513807d76d0c8ae57"
APP_DIRECTORY = "/app/RyuoPinMonitor"
APP_PATH = APP_DIRECTORY + "/RyuoPinMonitor.apk"
LABEL = b"u:object_r:system_file:s0\0"
MAX_ENTRIES = 5000
MAX_CONTENT_BYTES = 128 * 1024 * 1024


class BuildError(RuntimeError):
    pass


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def validate_file(path, expected_sha256):
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_file():
            raise BuildError(f"Input is not a regular, non-symlink file: {path}")
        actual = sha256(path)
        if actual != expected_sha256.lower():
            raise BuildError(f"Unexpected input SHA256 for {path}: {actual}")
        return {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": actual}
    except OSError as error:
        raise BuildError(f"Cannot validate input: {path}: {error}") from error


def prepare_output(path):
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise BuildError(f"Output already exists; preserving it: {path}")
    path.mkdir(parents=True, exist_ok=False)
    return path.resolve()


def require_write_target(image, allowed):
    image = Path(image)
    if allowed is None or image.is_symlink() or not image.is_file() or image.resolve() != Path(allowed).resolve():
        raise BuildError("Writable debugfs target is not the designated candidate copy")


def safe_image_path(path):
    if (not isinstance(path, str) or not path.startswith("/") or len(path) > 1024
            or any(ord(c) < 32 or ord(c) == 127 or c in '\\"' for c in path)
            or any(part in (".", "..") for part in path.split("/"))
            or str(PurePosixPath(path)) != path):
        raise BuildError(f"Unsafe image path: {path!r}")
    return path


def quoted_path(path):
    return '"' + safe_image_path(path) + '"'


def check_debugfs_result(returncode, stderr):
    errors = [line for line in stderr.splitlines() if line.strip() and not re.fullmatch(r"debugfs [0-9.]+(?: .*|)", line.strip())]
    if returncode != 0 or errors:
        raise BuildError("debugfs failed: " + "\n".join(errors or [f"exit {returncode}"]))


def parse_listing(text, include_dots=False):
    result = []
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = line.split("/")
        if len(fields) != 8 or fields[0] != "" or fields[-1] != "":
            raise BuildError(f"Unparsed directory row: {line!r}")
        try:
            inode, mode, uid, gid = int(fields[1]), int(fields[2], 8), int(fields[3]), int(fields[4])
            name = fields[5]
            size = int(fields[6]) if fields[6] else None
        except ValueError as error:
            raise BuildError(f"Malformed directory row: {line!r}") from error
        if inode == 0 and mode == 0 and uid == 0 and gid == 0 and name == "" and size == 0:
            continue
        if name in (".", ".."):
            if not include_dots:
                continue
        else:
            safe_image_path("/" + name)
        kind = "dir" if stat.S_ISDIR(mode) else "file" if stat.S_ISREG(mode) else "symlink" if stat.S_ISLNK(mode) else None
        if not kind or inode <= 0 or uid < 0 or gid < 0 or not name:
            raise BuildError(f"Unsupported directory entry: {line!r}")
        if kind == "file" and (size is None or not 0 <= size <= MAX_CONTENT_BYTES):
            raise BuildError("Invalid regular-file size")
        result.append(dict(name=name, inode=inode, mode=mode, uid=uid, gid=gid, size=size, kind=kind))
    return result


def app_layout(flat_app=False):
    if type(flat_app) is not bool:
        raise BuildError("Flat APK layout must be explicitly true or false")
    if flat_app:
        path = "/app/RyuoPinMonitor.apk"
        return path, ((path, "file", 0o100644),)
    return APP_PATH, ((APP_DIRECTORY, "dir", 0o40755), (APP_PATH, "file", 0o100644))


def compare_inventory(before, after, *, flat_app=False):
    app_path, additions = app_layout(flat_app)
    for inventory in (before, after):
        coverage = inventory.get("coverage", {})
        if (coverage.get("complete") is not True or type(coverage.get("entries")) is not int
                or coverage["entries"] != len(inventory["entries"])):
            raise BuildError("Partial or inconsistent filesystem inventory")
    if before["geometry"] != after["geometry"]:
        raise BuildError("Filesystem geometry, identity or features changed")
    old, new = before["entries"], after["entries"]
    for path in set(old) | set(new):
        safe_image_path(path)
    missing = set(old) - set(new)
    added = set(new) - set(old)
    if missing or added != {path for path, _, _ in additions}:
        raise BuildError(f"Unexpected tree changes: missing={sorted(missing)}, added={sorted(added)}")
    for path, original in old.items():
        if original != new[path]:
            raise BuildError(f"Existing entry changed: {path}")
    for path, kind, mode in additions:
        expected = {"kind": kind, "mode": mode, "uid": 0, "gid": 0,
                    "xattrs": {"security.selinux": LABEL.hex()}}
        if path == app_path:
            expected.update(size=APK_BYTES, sha256=APK_HASH)
        if any(new[path].get(key) != value for key, value in expected.items()):
            raise BuildError(f"Wrong added-entry content, owner, mode or label: {path}")
        if new[path].get("inode") in {entry["inode"] for entry in old.values()}:
            raise BuildError("Added entry aliases a stock inode")
    if len({new[path]["inode"] for path, _, _ in additions}) != len(additions):
        raise BuildError("Added file and directory alias the same inode")
    return {"ok": True, "preservedEntries": len(old), "addedPaths": sorted(added),
            "comparison": "Complete path/type/inode/ownership/mode/xattrs/link/content comparison"}


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def validate_stock_inventory(inventory):
    entries = inventory.get("entries")
    coverage = inventory.get("coverage", {})
    if (not isinstance(entries, dict) or len(entries) != STOCK_ENTRY_COUNT
            or coverage.get("complete") is not True or coverage.get("entries") != STOCK_ENTRY_COUNT):
        raise BuildError("Stock inventory does not cover the independently verified baseline")
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != STOCK_ENTRIES_SHA256:
        raise BuildError("Stock inventory differs from the independently verified baseline digest")


def validate_free_space(inventory, *, allow_full_readonly=False):
    free = inventory.get("freeSpace", {})
    shape = inventory.get("geometry", {})
    for key, maximum in (("blocks", shape.get("blocks")), ("inodes", shape.get("inodes"))):
        value = free.get(key)
        minimum = 0 if key == "blocks" and allow_full_readonly is True else 1
        if type(value) is not int or type(maximum) is not int or not minimum <= value <= maximum:
            raise BuildError(f"Invalid or exhausted free {key}: {value!r}")


def publish_candidate(candidate, staged_manifest, destination, manifest_path):
    """Publish without replacing any existing file; the image is the last commit."""
    manifest_created = False
    try:
        os.link(staged_manifest, manifest_path)
        manifest_created = True
        os.link(candidate, destination)
    except OSError as error:
        if manifest_created:
            try:
                if manifest_path.samefile(staged_manifest):
                    manifest_path.unlink()
            except OSError as cleanup_error:
                raise BuildError(f"Image not published; incomplete manifest cleanup failed: {cleanup_error}") from error
        raise BuildError(f"Candidate publication failed without replacing existing outputs: {error}") from error


class ImageTools:
    def __init__(self, work, writable_image=None):
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        self.writable_image = Path(writable_image).resolve() if writable_image else None
        self.counter = 0
        self.paths = {}
        self.wsl = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/wsl.exe")
        self.linux_work = self.path(self.work) if os.name == "nt" else str(self.work)

    def path(self, path):
        path = Path(path).resolve()
        if os.name != "nt":
            return str(path)
        if path not in self.paths:
            command = [self.wsl, "-d", "Ubuntu", "--exec", "wslpath", "-u", str(path)]
            run = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=15,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if run.returncode != 0 or not run.stdout.strip().startswith("/"):
                raise BuildError("Cannot translate the host workspace path for WSL")
            self.paths[path] = run.stdout.strip()
        return self.paths[path]

    def run(self, arguments, timeout=120):
        command = list(arguments)
        if os.name == "nt":
            command = [self.wsl, "-d", "Ubuntu", "--cd", self.linux_work, "--exec", *command]
        try:
            return subprocess.run(command, cwd=self.work, capture_output=True, encoding="utf-8", timeout=timeout,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError, UnicodeError) as error:
            raise BuildError(f"Host filesystem tool failed: {error}") from error

    def debugfs(self, query, image):
        run = self.run(["/usr/sbin/debugfs", "-R", query, self.path(image)])
        check_debugfs_result(run.returncode, run.stderr)
        return run.stdout

    def batch(self, queries, image, writable=False):
        if writable:
            require_write_target(image, self.writable_image)
        self.counter += 1
        command_file = self.work / f"commands-{self.counter:03}.txt"
        with command_file.open("x", encoding="utf-8") as stream:
            stream.write("\n".join(queries) + "\n")
        args = ["/usr/sbin/debugfs", *( ["-w"] if writable else []), "-f", self.path(command_file), self.path(image)]
        run = self.run(args)
        check_debugfs_result(run.returncode, run.stderr)
        return run.stdout

    def inventory(self, image, directory, output):
        if Path(image).is_symlink() or not Path(image).is_file():
            raise BuildError("Inventory requires a regular, non-symlink host image file")
        if Path(output).exists() or Path(output).is_symlink():
            raise BuildError(f"Inventory output already exists: {output}")
        if os.name == "nt":
            run = self.run(["python3", self.path(Path(__file__)), "_inventory", self.path(image),
                            self.path(directory), self.path(output)])
            if run.returncode != 0:
                raise BuildError("Inventory worker failed: " + run.stderr[-3000:])
            return json.loads(Path(output).read_text(encoding="utf-8"))
        return inventory_file(image, directory, output)


def filesystem_info(tools, image):
    text = tools.debugfs("stats", image)
    fields = dict(re.findall(r"^([^:\n]+):\s*(.*?)\s*$", text, re.MULTILINE))
    required = ("Filesystem UUID", "Filesystem features", "Filesystem volume name", "Last mounted on",
                "Block count", "Block size", "Inode count", "Free blocks", "Free inodes")
    if any(key not in fields for key in required) or fields.get("Filesystem magic number", "").lower() != "0xef53":
        raise BuildError("Incomplete or unsupported filesystem geometry")
    shape = {"uuid": fields["Filesystem UUID"], "features": fields["Filesystem features"],
            "label": fields["Filesystem volume name"], "mountedOn": fields["Last mounted on"],
            "blocks": int(fields["Block count"]), "blockSize": int(fields["Block size"]),
            "inodes": int(fields["Inode count"])}
    free = {"blocks": int(fields["Free blocks"]), "inodes": int(fields["Free inodes"])}
    return shape, free


def inventory_file(image, directory, output):
    if Path(output).exists() or Path(output).is_symlink():
        raise BuildError(f"Inventory output already exists: {output}")
    result = inventory_native(image, directory)
    write_json(output, result)
    return result


def inventory_native(image, directory):
    if Path(directory).exists() or Path(directory).is_symlink():
        raise BuildError(f"Inventory scratch directory already exists: {directory}")
    image = Path(image)
    if not image.is_file() or image.is_symlink():
        raise BuildError("Inventory requires a regular, non-symlink host image file")
    image, directory = image.resolve(), Path(directory).resolve()
    tools = ImageTools(directory)
    shape, free = filesystem_info(tools, image)
    entries, queue, visited = {}, deque(["/"]), set()
    root_rows = parse_listing(tools.debugfs('ls -l -p "/"', image), include_dots=True)
    root = next((row for row in root_rows if row["name"] == "."), None)
    if not root:
        raise BuildError("Missing filesystem root entry")
    entries["/"] = root
    while queue:
        parent = queue.popleft()
        if entries[parent]["inode"] in visited:
            raise BuildError("Directory inode cycle or alias")
        visited.add(entries[parent]["inode"])
        for row in parse_listing(tools.debugfs("ls -l -p " + quoted_path(parent), image)):
            path = safe_image_path(parent.rstrip("/") + "/" + row["name"])
            if path in entries or len(entries) >= MAX_ENTRIES:
                raise BuildError("Duplicate or excessive filesystem entries")
            entries[path] = row
            if row["kind"] == "dir":
                queue.append(path)
    total = sum(row["size"] for row in entries.values() if row["kind"] == "file")
    if total > MAX_CONTENT_BYTES:
        raise BuildError("Filesystem content exceeds the audit bound")
    dump_dir = directory / "data"
    dump_dir.mkdir(exist_ok=False)
    queries, pending = [], []
    for index, (path, row) in enumerate(sorted(entries.items())):
        row.pop("name")
        if row["kind"] != "file":
            row.pop("size", None)
        if row["kind"] == "symlink":
            text = tools.debugfs("stat " + quoted_path(path), image)
            match = re.search(r'^Fast link dest: "(.*)"\s*$', text, re.MULTILINE)
            if not match:
                raise BuildError(f"Unsupported symlink representation: {path}")
            row["target"] = match.group(1)
        row["xattrs"] = {}
        attrs = tools.debugfs("ea_list " + quoted_path(path), image)
        attr_index = 0
        for line in attrs.splitlines():
            if not line.strip() or line.strip() == "Extended attributes:":
                continue
            match = re.match(r"\s*([A-Za-z0-9_.-]+) \((\d+)\)(?: =.*)?$", line)
            if not match:
                raise BuildError(f"Unparsed extended attribute for {path}: {line!r}")
            key, length = match.group(1), int(match.group(2))
            if length > 1024 * 1024 or key in row["xattrs"]:
                raise BuildError("Invalid or repeated extended attribute")
            filename = f"data/{index:05}-attr-{attr_index:03}.bin"
            attr_index += 1
            queries.append(f'ea_get -f "{filename}" {quoted_path(path)} {key}')
            pending.append((path, key, length, directory / filename))
        if row["kind"] == "file":
            filename = f"data/{index:05}-file.bin"
            queries.append(f'dump {quoted_path(path)} "{filename}"')
            pending.append((path, None, row["size"], directory / filename))
    tools.batch(queries, image)
    for path, key, length, output in pending:
        if not output.is_file() or output.stat().st_size != length:
            raise BuildError(f"Incomplete content/attribute extraction: {path}, {key}")
        if key is None:
            entries[path]["sha256"] = sha256(output)
        else:
            entries[path]["xattrs"][key] = output.read_bytes().hex()
    return {"geometry": shape, "freeSpace": free, "entries": entries, "coverage": {"complete": True, "entries": len(entries),
             "regularFileBytes": total, "extendedAttributes": sum(len(row["xattrs"]) for row in entries.values())}}


def build_candidate(stock, apk, output, tools=None, *, allow_full_readonly=False, flat_app=False):
    app_path, additions = app_layout(flat_app)
    stock, apk = Path(stock), Path(apk)
    stock_meta, apk_meta = validate_file(stock, STOCK_HASH), validate_file(apk, APK_HASH)
    if stock_meta["bytes"] != STOCK_BYTES or apk_meta["bytes"] != APK_BYTES:
        raise BuildError("Pinned input size mismatch")
    output = prepare_output(output)
    work = output / ".work"
    work.mkdir()
    audit_dir = output / "audit"
    audit_dir.mkdir()
    stock_copy, apk_copy = output / "stock-product.img", output / "dashboard.apk"
    candidate = work / "candidate.img"
    shutil.copyfile(stock, stock_copy)
    shutil.copyfile(stock, candidate)
    shutil.copyfile(apk, apk_copy)
    shutil.copyfile(apk, work / "dashboard.apk")
    (work / "selinux-context.bin").write_bytes(LABEL)
    tools = tools or ImageTools(work, writable_image=candidate)
    before = tools.inventory(stock_copy, work / "before", audit_dir / "before.json")
    validate_stock_inventory(before)
    validate_free_space(before)
    shape = before["geometry"]
    if (shape["uuid"] != STOCK_UUID or shape["blocks"] != 4819 or shape["blockSize"] != 4096
            or shape["inodes"] != 304 or shape["label"] != "product" or shape["mountedOn"] != "/product"):
        raise BuildError("Stock image geometry differs from the selected board baseline")
    queries = ([f"mkdir {quoted_path(APP_DIRECTORY)}"] if not flat_app else [])
    queries.append(f'write "dashboard.apk" {quoted_path(app_path)}')
    for path, _, mode in additions:
        queries += [f"set_inode_field {quoted_path(path)} uid 0", f"set_inode_field {quoted_path(path)} gid 0",
                    f"set_inode_field {quoted_path(path)} mode 0{mode:o}",
                    f'ea_set -f "selinux-context.bin" {quoted_path(path)} security.selinux']
    tools.batch(queries, candidate, writable=True)
    after = tools.inventory(candidate, work / "after", audit_dir / "after.json")
    # A deliberately full read-only product is valid: writable app data lives on
    # /data. Stock inputs still require free space; inode exhaustion is forbidden.
    validate_free_space(after, allow_full_readonly=allow_full_readonly)
    comparison = compare_inventory(before, after, flat_app=flat_app)
    fsck = tools.run(["/usr/sbin/e2fsck", "-f", "-n", tools.path(candidate)])
    (audit_dir / "e2fsck.txt").write_text(fsck.stdout + fsck.stderr, encoding="utf-8")
    if fsck.returncode != 0:
        raise BuildError("Candidate filesystem check failed; see audit/e2fsck.txt")
    validate_file(stock, STOCK_HASH)
    validate_file(stock_copy, STOCK_HASH)
    validate_file(apk, APK_HASH)
    validate_file(apk_copy, APK_HASH)
    if candidate.stat().st_size != STOCK_BYTES:
        raise BuildError("Candidate image size changed")
    destination = output / "product-ryuo-pinmon.img"
    if candidate.resolve().parent != work.resolve() or output.resolve() not in candidate.resolve().parents:
        raise BuildError("Invalid candidate publication paths")
    candidate_meta = {"path": destination.name, "bytes": candidate.stat().st_size, "sha256": sha256(candidate)}
    versions = tools.run(["/usr/sbin/debugfs", "-V"])
    if versions.returncode != 0 or not (versions.stdout + versions.stderr).strip():
        raise BuildError("Cannot verify the filesystem tool version")
    manifest = {"createdAtUtc": datetime.now(timezone.utc).isoformat(), "schemaVersion": 2,
                "device": {"board": "cm16", "baseFirmware": "V1.0.11"},
                "deploymentStatus": "OFFLINE_UNFLASHED_CANDIDATE", "scope": "product partition only",
                "stock": stock_meta, "apk": apk_meta, "package": "local.ryuo.pinmon",
                "candidate": candidate_meta, "preservation": comparison, "geometry": shape,
                "appPath": app_path,
                "stockInventorySha256": STOCK_ENTRIES_SHA256, "freeSpace": after["freeSpace"],
                "requiresReadOnlyProduct": allow_full_readonly is True and after["freeSpace"]["blocks"] == 0,
                "toolVersion": versions.stdout.strip() + versions.stderr.strip(),
                "unchangedInputsVerified": True, "filesystemCheck": "e2fsck -fn passed",
                "unchangedHardwareArtifacts": ["kernel", "vendor drivers", "panel settings", "uboot", "recovery", "vbmeta"],
                "deploymentLimits": ["Not an ASUS-signed OTA or complete factory image",
                                     "Offline audit does not verify device boot or restoration; retain separate hardware transaction evidence",
                                     "Cold unbrick remains untested",
                                     "Stock launcher/default behavior retained; existing host launcher opens dashboard"]}
    write_json(audit_dir / "preservation.json", comparison)
    staged_manifest = work / "manifest.json"
    write_json(staged_manifest, manifest)
    resolved_work = work.resolve()
    if work.is_symlink() or resolved_work.parent != output.resolve() or resolved_work.name != ".work":
        raise BuildError("Refusing cleanup outside the verified build workspace")
    publish_candidate(candidate, staged_manifest, destination, output / "manifest.json")
    try:
        shutil.rmtree(resolved_work)
    except OSError as error:
        print(f"Build completed; scratch cleanup warning for {resolved_work}: {error}", file=sys.stderr)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    build = subcommands.add_parser("build")
    build.add_argument("stock", type=Path)
    build.add_argument("apk", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--allow-full-readonly", action="store_true",
                       help="Allow zero free blocks after the audited build; deployment must verify /product is read-only")
    worker = subcommands.add_parser("_inventory", help=argparse.SUPPRESS)
    worker.add_argument("image", type=Path)
    worker.add_argument("workspace", type=Path)
    worker.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "_inventory":
            result = inventory_file(args.image, args.workspace, args.output)
            print(json.dumps(result["coverage"]))
        else:
            result = build_candidate(args.stock, args.apk, args.output,
                                     allow_full_readonly=args.allow_full_readonly)
            print(json.dumps({"candidate": result["candidate"], "preservation": result["preservation"],
                              "deploymentStatus": result["deploymentStatus"]}, indent=2))
    except (BuildError, OSError, ValueError) as error:
        print(f"Build failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
