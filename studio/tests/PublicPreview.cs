// Developer-only viewer for the isolated illustrative server. No device bridge.
using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class PublicPreview : Form
{
    private readonly WebView2 view = new WebView2();
    private readonly Uri address;
    private readonly string profile;
    [STAThread]
    private static void Main(string[] args)
    {
        Uri uri;
        if (args.Length == 0)
        {
            string config=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"public-preview.txt");
            if (!File.Exists(config)) return;
            args=File.ReadAllLines(config);
        }
        if (args.Length != 2 || !Uri.TryCreate(args[0], UriKind.Absolute, out uri) || uri.Scheme != "http" || uri.Host != "127.0.0.1" || uri.Port < 1024 || !Path.IsPathRooted(args[1])) return;
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new PublicPreview(uri,args[1]));
    }
    private PublicPreview(Uri uri,string folder)
    {
        address=uri;profile=folder;Text="RYUO Studio · Illustrative public preview";
        ClientSize=new Size(1600,1000);StartPosition=FormStartPosition.CenterScreen;BackColor=Color.FromArgb(12,14,18);
        view.Dock=DockStyle.Fill;Controls.Add(view);Shown+=Ready;
    }
    private async void Ready(object sender,EventArgs args)
    {
        try
        {
            var environment=await CoreWebView2Environment.CreateAsync(null,profile);
            await view.EnsureCoreWebView2Async(environment);
            view.CoreWebView2.Settings.AreDevToolsEnabled=false;view.CoreWebView2.Settings.AreDefaultContextMenusEnabled=false;
            view.CoreWebView2.Navigate(address.AbsoluteUri);
        }
        catch(Exception error){MessageBox.Show(this,error.Message,"Illustrative preview");}
    }
    protected override void OnFormClosed(FormClosedEventArgs args){view.Dispose();base.OnFormClosed(args);}
}
