using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace RyuoStudio
{
    internal static class HostPolicy
    {
        public static bool BlocksFirmwareClose(string json, int bridgePid)
        {
            try
            {
                if (String.IsNullOrEmpty(json) || json.Length > 4096) return true;
                var record = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
                if (record == null || !record.ContainsKey("pid") || !(record["pid"] is int)) return true;
                if ((int)record["pid"] != bridgePid) return false;
                return !record.ContainsKey("busy") || !(record["busy"] is bool) || (bool)record["busy"];
            }
            catch (ArgumentException) { return true; }
            catch (InvalidOperationException) { return true; }
        }
        public static bool TryPreviewMode(string[] args, out bool preview)
        {
            preview = args != null && args.Length == 1 && args[0] == "--weather-preview";
            return args != null && (args.Length == 0 || preview || args.Length == 1 && args[0] == "--startup");
        }

        public static bool TryReady(string json, int expectedPid, out Uri address)
        {
            address = null;
            if (String.IsNullOrEmpty(json) || json.Length > 4096) return false;
            try
            {
                var record = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
                if (record == null || !record.ContainsKey("pid") || !(record["pid"] is int) || (int)record["pid"] != expectedPid || !record.ContainsKey("url")) return false;
                string url = record["url"] as string;
                Uri parsed;
                if (url == null || !Regex.IsMatch(url, @"^http://127\.0\.0\.1:[0-9]+/$") || !Uri.TryCreate(url, UriKind.Absolute, out parsed)) return false;
                if (parsed.Host != "127.0.0.1" || parsed.Scheme != "http" || parsed.Port < 1 || parsed.Port > 65535) return false;
                address = parsed;
                return true;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
        }

        public static bool TryEndpoints(string json, int expectedPid, out Uri address, out Uri deviceAddress)
        {
            deviceAddress = null;
            if (!TryReady(json, expectedPid, out address)) return false;
            try
            {
                var serializer = new JavaScriptSerializer();
                var record = serializer.DeserializeObject(json) as Dictionary<string, object>;
                if (!record.ContainsKey("deviceReadOnly") || !(record["deviceReadOnly"] is bool) || !(bool)record["deviceReadOnly"] || !record.ContainsKey("deviceUrl")) return false;
                Uri candidate;
                if (!TryReady(serializer.Serialize(new { url = record["deviceUrl"], pid = expectedPid }), expectedPid, out candidate)) return false;
                if (candidate.Port < 1024 || candidate.Port == 8765 || candidate.Port == address.Port) return false;
                deviceAddress = candidate;
                return true;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
        }

        public static bool AllowsNavigation(Uri app, string target)
        {
            Uri next;
            if (app == null || String.IsNullOrEmpty(target) || !target.StartsWith("http://127.0.0.1:", StringComparison.Ordinal) || !Uri.TryCreate(target, UriKind.Absolute, out next)) return false;
            if (next.Scheme != app.Scheme || next.Host != app.Host || next.Port != app.Port || next.UserInfo.Length != 0 || next.Query.Length != 0) return false;
            return next.AbsolutePath == "/" || next.AbsolutePath == "/index.html" || next.AbsolutePath == "/api/export";
        }

        public static bool IsDraft(string json)
        {
            if (String.IsNullOrEmpty(json) || json.Length > 65536) return false;
            try
            {
                var record = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
                return record != null && record.ContainsKey("format") && (record["format"] as string) == "ryuo-studio-draft"
                    && record.ContainsKey("version") && record["version"] is int && (int)record["version"] == 1
                    && record.ContainsKey("pending") && record["pending"] is bool
                    && record.ContainsKey("revision") && record["revision"] is int && (int)record["revision"] >= 0
                    && record.ContainsKey("settings") && record["settings"] is Dictionary<string, object>;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
        }
    }
}
