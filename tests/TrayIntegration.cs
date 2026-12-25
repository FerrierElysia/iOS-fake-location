using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Runtime.InteropServices;
using System.Windows.Forms;
class TrayIntegration {
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr hwnd,int n);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr hwnd);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr hwnd,int msg,IntPtr wParam,IntPtr lParam);
    static Form f;
    static NotifyIcon icon;
    static EventWaitHandle activate = new EventWaitHandle(false,EventResetMode.AutoReset);
    static EventWaitHandle browse = new EventWaitHandle(false,EventResetMode.AutoReset);
    static bool legacy, viaTray;
    static int failures;
    static object Field(string name) {
        return f.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(f);
    }
    static void Check(bool ok,string name) {
        Console.WriteLine((ok?"PASS ":"FAIL ")+name);
        if(!ok) failures++;
    }
    static void Click(string ev) {
        var m=typeof(NotifyIcon).GetMethod(ev,BindingFlags.NonPublic|BindingFlags.Instance);
        if(m==null)throw new Exception(ev);
        bool mouse=ev.StartsWith("OnMouse");
        EventArgs e=mouse?(EventArgs)new MouseEventArgs(MouseButtons.Left,ev.Contains("Double")?2:1,0,0,0):EventArgs.Empty;
        m.Invoke(icon,m.GetParameters().Length==0?null:new object[]{e});
    }
    static bool Restored() {
        bool screen=false;
        foreach(var s in Screen.AllScreens) {
            var r=Rectangle.Intersect(s.WorkingArea,f.Bounds);
            if(r.Width>=300 && r.Height>=180)screen=true;
        }
        return f.Visible && IsWindowVisible(f.Handle) && !IsIconic(f.Handle) && f.WindowState!=FormWindowState.Minimized && screen;
    }
    static async Task Cycle(string key,bool native,bool max) {
        f.WindowState=max?FormWindowState.Maximized:FormWindowState.Normal;
        await Task.Delay(100);
        if(native)ShowWindow(f.Handle,6);
        else SendMessage(f.Handle,0x112,(IntPtr)0xf020,IntPtr.Zero);
        await Task.Delay(230);
        Check(!IsWindowVisible(f.Handle) && icon.Visible,key+" hidden");
        switch(key){
            case "single":Click("OnMouseClick");break;
            case "double":Click("OnDoubleClick");break;
            case "balloon":Click("OnBalloonTipClicked");break;
            case "menu":icon.ContextMenuStrip.Items[0].PerformClick();break;
            case "repeat":for(int i=0;i<4;i++)Click("OnMouseClick");break;
            default:activate.Set();break;
        }
        await Task.Delay(480);
        bool ok=Restored()&&IsZoomed(f.Handle)==max;
        Check(ok,key+" restore "+(max?"max":"normal")+" visible="+IsWindowVisible(f.Handle)+" iconic="+IsIconic(f.Handle)+" state="+f.WindowState);
        if(!ok && legacy) {
            ShowWindow(f.Handle,9);f.WindowState=FormWindowState.Normal; f.Show();await Task.Delay(130);
        }
    }
    [STAThread] static int Main(string[] args){
        legacy=Array.IndexOf(args,"--legacy")>=0;
        viaTray=Array.IndexOf(args,"--tray-exit")>=0;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var a=Assembly.LoadFrom(Path.GetFullPath("FakeLoc.exe"));
        f=(Form)Activator.CreateInstance(a.GetType("Desktop"),new object[]{false,activate,browse});
        icon=(NotifyIcon)Field("tray");
        f.Shown+=async delegate{
            try {
                for(int i=0;i<200&&!File.Exists("loaded.txt");i++)await Task.Delay(80);
                if(!File.Exists("loaded.txt"))throw new Exception("WebView2 never loaded");
                ShowWindow(f.Handle,9);
                await Task.Delay(320);
                object view=Field("view");
                Check(view!=null && Restored(),"startup");
                if(viaTray){
                    ShowWindow(f.Handle,6);
                    await Task.Delay(320);
                    Check(!IsWindowVisible(f.Handle),"hidden before tray exit");
                    icon.ContextMenuStrip.Items[icon.ContextMenuStrip.Items.Count-1].PerformClick();
                    return;
                }
                await Cycle("single",false,false);
                await Cycle("menu",true,false);
                await Cycle("activation",false,false);
                await Cycle("double",true,true);
                if(!legacy){
                    await Cycle("single",true,true);
                    await Cycle("activation",true,true);
                    await Cycle("menu",false,true);
                    await Cycle("balloon",false,false);
                    await Cycle("repeat",true,false);
                    f.Location=new Point(-18000,-15000);
                    await Task.Delay(80);
                    activate.Set();
                    await Task.Delay(500);
                    Check(Restored(),"off-screen recovery");
                }
                Check(view==Field("view")&&!File.Exists("shutdown.txt"),"same WebView and backend");
            } catch (Exception e) {Console.WriteLine(e);failures++;}
            SendMessage(f.Handle,0x112,(IntPtr)0xf060,IntPtr.Zero);
        };
        Application.Run(f);
        Check(File.Exists("shutdown.txt")&&File.Exists("exit.txt"),viaTray?"tray exit":"title bar close");
        return failures;
    }
}
