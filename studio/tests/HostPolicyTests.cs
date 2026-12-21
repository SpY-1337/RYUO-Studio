using System;
using System.IO;
using RyuoStudio;

internal static class HostPolicyTests
{
    private static int count;
    private static void Check(bool condition, string name) { if (!condition) throw new Exception(name); count++; }
    public static int Main()
    {
        bool preview;
        var firmwareGuard = typeof(HostPolicy).GetMethod("BlocksFirmwareClose");
        Check(firmwareGuard != null,"native close must check the live bridge's firmware marker independently of WebView");
        if (firmwareGuard != null)
        {
            string marker="{\"format\":\"ryuo-firmware-operation\",\"version\":1,\"pid\":123,\"busy\":true}";
            Check((bool)firmwareGuard.Invoke(null,new object[]{marker,123}),"live firmware marker blocks close");
            Check(!(bool)firmwareGuard.Invoke(null,new object[]{marker,124}),"stale marker from a different bridge does not block close");
            Check((bool)firmwareGuard.Invoke(null,new object[]{"malformed",123}),"unreadable active marker fails closed");
        }
        Check(HostPolicy.TryPreviewMode(new string[0],out preview)&&!preview,"ordinary startup keeps production mode");
        Check(HostPolicy.TryPreviewMode(new string[]{"--weather-preview"},out preview)&&preview,"explicit isolated weather preview");
        Check(!HostPolicy.TryPreviewMode(new string[]{"--data-dir","C:/Windows"},out preview),"no arbitrary data-directory override");
        Check(!HostPolicy.TryPreviewMode(new string[]{"--weather-preview","--control-device"},out preview),"no extra flags in preview");
        Check(!HostPolicy.TryPreviewMode(null,out preview),"invalid launch arguments rejected");
        Check(HostPolicy.TryPreviewMode(new string[]{"--startup"},out preview)&&!preview,"login launch uses production mode");
        Check(!HostPolicy.TryPreviewMode(new string[]{"--startup","--weather-preview"},out preview),"login and isolated preview never mix");
        Uri app;
        Check(HostPolicy.TryReady("{\"url\":\"http://127.0.0.1:54321/\",\"pid\":123}",123,out app),"valid owned ready record");
        Check(HostPolicy.AllowsNavigation(app,"http://127.0.0.1:54321/"),"app document");
        Check(HostPolicy.AllowsNavigation(app,"http://127.0.0.1:54321/api/export"),"settings download");
        foreach (string target in new string[] {"https://example.com/","http://127.0.0.1:54322/","file:///C:/Windows/win.ini","javascript:alert(1)","http://localhost:54321/","http://127.0.0.1:54321/api/settings"})
            Check(!HostPolicy.AllowsNavigation(app,target),"blocked navigation "+target);
        foreach (string url in new string[] {"http://example.com:54321/","http://127.1:54321/","http://2130706433:54321/","http://127.0.0.1:54321/?x=1","http://user@127.0.0.1:54321/","http://127.0.0.1:54321/elsewhere"})
            Check(!HostPolicy.TryReady("{\"url\":\""+url+"\",\"pid\":123}",123,out app),"blocked ready "+url);
        Check(!HostPolicy.TryReady("{\"url\":\"http://127.0.0.1:54321/\",\"pid\":124}",123,out app),"wrong process");
        Check(!HostPolicy.TryReady("[]",123,out app),"wrong JSON root");
        Check(!HostPolicy.TryReady("{broken",123,out app),"invalid JSON");
        Uri device;
        string endpoints="{\"url\":\"http://127.0.0.1:54321/\",\"deviceUrl\":\"http://127.0.0.1:54322/\",\"deviceReadOnly\":true,\"pid\":123}";
        Check(HostPolicy.TryEndpoints(endpoints,123,out app,out device)&&device.Port==54322,"owned read-only endpoint");
        Check(!HostPolicy.TryEndpoints(endpoints.Replace("54322","54321"),123,out app,out device),"desktop endpoint never device endpoint");
        Check(!HostPolicy.TryEndpoints(endpoints.Replace("true","false"),123,out app,out device),"read-only contract required");
        Check(!HostPolicy.TryEndpoints(endpoints.Replace("54322","8765"),123,out app,out device),"collector endpoint excluded");
        string draft="{\"format\":\"ryuo-studio-draft\",\"version\":1,\"pending\":true,\"revision\":0,\"settings\":{\"accent\":\"blue\"}}";
        Check(HostPolicy.IsDraft(draft),"valid recovery envelope");
        Check(!HostPolicy.IsDraft("[]"),"reject recovery array");
        Check(!HostPolicy.IsDraft(draft.Replace("true","null")),"reject invalid pending marker");
        Check(!HostPolicy.IsDraft(draft.Replace("ryuo-studio-draft","other")),"reject unknown recovery format");
        string directory=Path.Combine(Path.GetTempPath(),"ryuo-draft-test-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            string path=Path.Combine(directory,"close-draft.json");
            DraftStore.Write(path,draft);Check(File.ReadAllText(path)==draft,"pending draft durable roundtrip");
            Check(!DraftStore.PreserveCapture(path,"{\"format\":\"ryuo-studio-not-ready\",\"version\":1}"),"bootstrap incomplete skips capture");
            Check(File.ReadAllText(path)==draft,"bootstrap close preserves pending recovery bytes");
            bool rejected=false;try { DraftStore.PreserveCapture(path,"null"); } catch(InvalidDataException) { rejected=true; }
            Check(rejected&&File.ReadAllText(path)==draft,"invalid capture cannot replace pending recovery");
            string next=draft.Replace("blue","amber");DraftStore.Write(path,next);
            Check(File.ReadAllText(path)==next,"new draft atomically replaces current");
            string[] backups=Directory.GetFiles(directory,"close-draft.previous-*.json");
            Check(backups.Length==1&&File.ReadAllText(backups[0])==draft,"previous pending draft retained");
        }
        finally { foreach(string path in Directory.GetFiles(directory))File.Delete(path);Directory.Delete(directory); }
        Console.WriteLine(count+" native policy checks passed");
        return 0;
    }
}
