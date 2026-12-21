using System;
using System.IO;
using System.Text;
using System.Security.Cryptography;
using System.Collections.Generic;
using System.Web.Script.Serialization;

namespace RyuoStudio
{
    internal static class DraftStore
    {
        public static bool PreserveCapture(string path, string json)
        {
            if (!String.IsNullOrEmpty(json) && json.Length <= 65536)
            {
                try
                {
                    var status = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
                    if (status != null && status.Count == 2 && status.ContainsKey("format") && (status["format"] as string) == "ryuo-studio-not-ready"
                        && status.ContainsKey("version") && status["version"] is int && (int)status["version"] == 1) return false;
                }
                catch (ArgumentException) { }
                catch (InvalidOperationException) { }
            }
            Write(path, json);
            return true;
        }

        private static void DurableFile(string path, byte[] bytes)
        {
            using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            { file.Write(bytes, 0, bytes.Length); file.Flush(true); }
        }

        public static void Write(string path, string json)
        {
            if (!HostPolicy.IsDraft(json)) throw new InvalidDataException("The editor did not return a valid recovery draft.");
            string directory = Path.GetDirectoryName(path);
            Directory.CreateDirectory(directory);
            if (File.Exists(path))
            {
                if (new FileInfo(path).Length > 65536) throw new InvalidDataException("Existing recovery draft is too large to replace safely.");
                byte[] previous = File.ReadAllBytes(path);
                string text = Encoding.UTF8.GetString(previous);
                bool retain = !HostPolicy.IsDraft(text);
                if (!retain)
                {
                    var record = (Dictionary<string, object>)new JavaScriptSerializer().DeserializeObject(text);
                    retain = (bool)record["pending"];
                }
                if (retain)
                {
                    string hash;
                    using (var sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(previous)).Replace("-", "").Substring(0, 16);
                    string backup = Path.Combine(directory, "close-draft.previous-" + hash + ".json");
                    if (!File.Exists(backup)) DurableFile(backup, previous);
                    else if (!Convert.ToBase64String(File.ReadAllBytes(backup)).Equals(Convert.ToBase64String(previous), StringComparison.Ordinal)) throw new InvalidDataException("Recovery backup does not match.");
                }
            }
            string temporary = Path.Combine(directory, ".close-draft-" + Guid.NewGuid().ToString("N") + ".tmp");
            try
            {
                DurableFile(temporary, new UTF8Encoding(false).GetBytes(json));
                if (File.Exists(path)) File.Replace(temporary, path, null);
                else File.Move(temporary, path);
            }
            finally { if (File.Exists(temporary)) File.Delete(temporary); }
        }
    }
}
