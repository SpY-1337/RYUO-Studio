using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Collections.Generic;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Win32;

namespace RyuoStudio
{
    internal static class Program
    {
        [DllImport("user32.dll")] private static extern bool SetProcessDpiAwarenessContext(IntPtr context);
        [STAThread]
        private static void Main(string[] args)
        {
            bool preview;
            if (!HostPolicy.TryPreviewMode(args, out preview)) { MessageBox.Show("Use --startup for a minimized login launch or --weather-preview for the separate PC preview.", "RYUO Studio"); return; }
            bool login = args.Length == 1 && args[0] == "--startup";
            bool created;
            string user = WindowsIdentity.GetCurrent().User.Value;
            using (var singleton = new Mutex(true, @"Local\RYUOStudio." + user + (preview ? ".WeatherPreview" : ""), out created))
            {
                if (!created) { if (!login) MessageBox.Show("RYUO Studio is already running.", "RYUO Studio"); return; }
                try { SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch (EntryPointNotFoundException) { }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new StudioWindow(preview, login));
            }
        }
    }

    internal sealed class StudioWindow : Form
    {
        private readonly string dataDirectory;
        private readonly bool previewOnly;
        private readonly bool loginLaunch;
        private readonly Label startup = new Label();
        private readonly WebView2 browser = new WebView2();
        private Process bridge;
        private bool closing;
        private bool closeApproved;
        private bool closePending;
        private bool pageReady;
        private Uri appAddress;

        internal StudioWindow(bool preview, bool login)
        {
            previewOnly = preview; loginLaunch = login;
            string production = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "RYUO Studio");
            dataDirectory = preview ? Path.Combine(production, "Weather preview") : production;
            Directory.CreateDirectory(dataDirectory);
            if (preview && !File.Exists(Path.Combine(dataDirectory, "settings.json")) && File.Exists(Path.Combine(production, "settings.json")))
                File.Copy(Path.Combine(production, "settings.json"), Path.Combine(dataDirectory, "settings.json"));
            Text = preview ? "RYUO Studio · Desktop preview" : "RYUO Studio";
            BackColor = Color.FromArgb(14, 16, 18);
            ForeColor = Color.FromArgb(210, 230, 220);
            ClientSize = new Size(1440, 900);
            MinimumSize = new Size(1120, 760);
            StartPosition = FormStartPosition.CenterScreen;
            if (login) WindowState = FormWindowState.Minimized;
            startup.Text = "Connecting your live sensors…";
            startup.Dock = DockStyle.Fill;
            startup.TextAlign = ContentAlignment.MiddleCenter;
            startup.Font = new Font("Segoe UI", 13);
            browser.Dock = DockStyle.Fill;
            browser.DefaultBackgroundColor = BackColor;
            browser.Visible = false;
            Controls.Add(browser); Controls.Add(startup);
            Shown += async delegate { await Initialize(); };
            Resize += delegate { if (browser.CoreWebView2 != null) browser.Visible = WindowState != FormWindowState.Minimized; };
            if (!preview) SystemEvents.PowerModeChanged += PowerChanged;
        }

        private void PowerChanged(object sender, PowerModeChangedEventArgs args)
        {
            if (args.Mode != PowerModes.Resume || closing || bridge == null) return;
            try { if (!bridge.HasExited) { bridge.StandardInput.Write('R'); bridge.StandardInput.Flush(); Log("Windows resume: cooler verification requested"); } }
            catch (IOException error) { Log(error.Message); }
            catch (InvalidOperationException error) { Log(error.Message); }
        }

        protected override void OnFormClosed(FormClosedEventArgs args)
        {
            if (!previewOnly) SystemEvents.PowerModeChanged -= PowerChanged;
            base.OnFormClosed(args);
        }

        private static string Quote(string value)
        {
            if (value.IndexOf('"') >= 0) throw new ArgumentException("Invalid path");
            return "\"" + value + "\"";
        }

        private void Log(string message)
        {
            try
            {
                Directory.CreateDirectory(dataDirectory);
                string path = Path.Combine(dataDirectory, "studio.log");
                lock (startup)
                {
                    if (File.Exists(path) && new FileInfo(path).Length > 1024 * 1024) File.WriteAllText(path, "");
                    File.AppendAllText(path, DateTime.UtcNow.ToString("o") + " " + message + Environment.NewLine);
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        private async Task Initialize()
        {
            try
            {
                Directory.CreateDirectory(dataDirectory);
                string root = AppDomain.CurrentDomain.BaseDirectory;
                string python = Path.Combine(root, "runtime", "python.exe");
                string script = Path.Combine(root, "host", "run_studio.py");
                if (!File.Exists(python) || !File.Exists(script)) throw new FileNotFoundException("Keep the complete RYUO Studio folder together.");
                bridge = new Process();
                bridge.StartInfo = new ProcessStartInfo(python, "-I -B " + Quote(script) + " --assets " + Quote(Path.Combine(root, "ui")) + " --data-dir " + Quote(dataDirectory) + " --parent-pipe" + (previewOnly ? " --preview-only" : " --launcher-exe " + Quote(Application.ExecutablePath)))
                {
                    UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = root,
                    RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true
                };
                bridge.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs args) { if (args.Data != null) Log("Bridge: " + args.Data); };
                bridge.Start(); bridge.BeginErrorReadLine();
                Task<string> ready = bridge.StandardOutput.ReadLineAsync();
                if (await Task.WhenAny(ready, Task.Delay(10000)) != ready) throw new TimeoutException("Local sensor service did not start within 10 seconds.");
                Uri deviceAddress;
                if (!HostPolicy.TryEndpoints(await ready, bridge.Id, out appAddress, out deviceAddress)) throw new InvalidDataException("Local service did not provide valid owned desktop and read-only device addresses.");
                if (closing) return;
                string active = new JavaScriptSerializer().Serialize(new { url = appAddress.AbsoluteUri, deviceUrl = deviceAddress.AbsoluteUri, deviceReadOnly = true, bridgePid = bridge.Id, appPid = Process.GetCurrentProcess().Id, version = "0.8.1", loginLaunch = loginLaunch });
                File.WriteAllText(Path.Combine(dataDirectory, "active.json"), active);
                Task webview = InitializeWebView();
                if (await Task.WhenAny(webview, Task.Delay(20000)) != webview) throw new TimeoutException("WebView2 did not initialize within 20 seconds.");
                await webview;
                if (closing) return;
                startup.Visible = false;
                browser.Visible = WindowState != FormWindowState.Minimized;
                browser.BringToFront();
                Log("Started " + appAddress.AbsoluteUri + "; bridge PID " + bridge.Id);
            }
            catch (Exception error)
            {
                Log(error.ToString()); StopBridge();
                if (!closing)
                {
                    startup.Text = "RYUO Studio could not start.\n\n" + error.Message + "\n\nDetails: " + Path.Combine(dataDirectory, "studio.log");
                    startup.Visible = true; startup.BringToFront();
                }
            }
        }

        private async Task InitializeWebView()
        {
            var environment = await CoreWebView2Environment.CreateAsync(null, Path.Combine(dataDirectory, "WebView2"), null);
            if (closing) return;
            await browser.EnsureCoreWebView2Async(environment);
            if (closing) return;
            var core = browser.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsWebMessageEnabled = false;
            core.DOMContentLoaded += delegate { pageReady = true; };
            core.NavigationStarting += delegate(object sender, CoreWebView2NavigationStartingEventArgs args) { if (!HostPolicy.AllowsNavigation(appAddress, args.Uri)) args.Cancel = true; };
            core.NewWindowRequested += delegate(object sender, CoreWebView2NewWindowRequestedEventArgs args) { args.Handled = true; };
            core.PermissionRequested += delegate(object sender, CoreWebView2PermissionRequestedEventArgs args) { args.State = CoreWebView2PermissionState.Deny; };
            core.Navigate(appAddress.AbsoluteUri);
        }

        private void StopBridge()
        {
            if (bridge == null) return;
            try
            {
                if (!bridge.HasExited)
                {
                    bridge.StandardInput.Close();
                    if (!bridge.WaitForExit(9000)) bridge.Kill();
                }
            }
            catch (InvalidOperationException) { }
            catch (System.ComponentModel.Win32Exception error) { Log(error.Message); }
        }

        private async Task<string> ScriptWithDeadline(string script, int milliseconds)
        {
            Task<string> pending = browser.CoreWebView2.ExecuteScriptAsync(script);
            if (await Task.WhenAny(pending, Task.Delay(milliseconds)) != pending) throw new TimeoutException("The editor did not finish saving in time.");
            return await pending;
        }

        private async Task<string> FlushEditor()
        {
            // ExecuteScriptAsync serializes the immediate JS value, not an awaited
            // Promise. Start the flush, then read its plain completion record.
            await ScriptWithDeadline("window.RyuoStudio.beginClose()", 1000);
            var deadline = Stopwatch.StartNew();
            while (deadline.ElapsedMilliseconds < 5000)
            {
                string result = await ScriptWithDeadline("window.RyuoStudio.closeResult()", 1000);
                if (result != "null") return result;
                await Task.Delay(50);
            }
            throw new TimeoutException("Pending settings were retained for recovery.");
        }

        private bool FirmwareOperationActive()
        {
            try
            {
                if (bridge == null || bridge.HasExited) return false;
                string marker = Path.Combine(dataDirectory, "firmware-operation.json");
                if (!File.Exists(marker)) return false;
                if (new FileInfo(marker).Length > 4096) return true;
                return HostPolicy.BlocksFirmwareClose(File.ReadAllText(marker), bridge.Id);
            }
            catch (IOException) { return true; }
            catch (UnauthorizedAccessException) { return true; }
            catch (InvalidOperationException) { return true; }
        }

        protected override async void OnFormClosing(FormClosingEventArgs args)
        {
            if (FirmwareOperationActive())
            {
                args.Cancel = true; base.OnFormClosing(args);
                MessageBox.Show(this, "The cooler firmware operation is still running. Keep Studio open and power/USB connected. A read-only backup can be cancelled in the firmware installer.", "RYUO Studio", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            if (closeApproved || !pageReady)
            {
                closing = true; StopBridge(); browser.Dispose(); base.OnFormClosing(args); return;
            }
            args.Cancel = true;
            base.OnFormClosing(args);
            if (closePending) return;
            closePending = true; browser.Enabled = false;
            bool durable = false;
            try
            {
                string captured = await ScriptWithDeadline("window.RyuoStudio.captureDraft()", 2500);
                bool loaded = DraftStore.PreserveCapture(Path.Combine(dataDirectory, "close-draft.json"), captured);
                durable = true;
                if (loaded)
                {
                    string flushed = await FlushEditor();
                    var serializer = new JavaScriptSerializer();
                    var result = serializer.DeserializeObject(flushed) as Dictionary<string, object>;
                    if (result == null || !result.ContainsKey("draft")) throw new InvalidDataException("Missing close acknowledgement.");
                    if (result.ContainsKey("firmwareBusy") && result["firmwareBusy"] is bool && (bool)result["firmwareBusy"])
                    {
                        browser.Enabled = true; closePending = false;
                        MessageBox.Show(this, "The cooler firmware operation is still running. Keep Studio open and power/USB connected. You can cancel a read-only backup from the firmware installer.", "RYUO Studio", MessageBoxButtons.OK, MessageBoxIcon.Information);
                        return;
                    }
                    DraftStore.Write(Path.Combine(dataDirectory, "close-draft.json"), serializer.Serialize(result["draft"]));
                }
            }
            catch (Exception error)
            {
                Log("Close: " + error);
                if (!durable)
                {
                    browser.Enabled = true; closePending = false;
                    MessageBox.Show(this, "Your pending settings could not be preserved. Studio will stay open so you can retry.\n\n" + error.Message, "RYUO Studio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
            }
            closeApproved = true;
            Close();
        }
    }
}
