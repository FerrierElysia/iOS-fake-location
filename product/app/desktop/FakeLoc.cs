using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("FakeLoc")]
[assembly: AssemblyDescription("FakeLoc 桌面控制台")]
[assembly: AssemblyProduct("FakeLoc")]
[assembly: AssemblyVersion("2.1.1.0")]
[assembly: AssemblyFileVersion("2.1.1.0")]

internal static class Program {
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int process);
    static void HandOffFocus() {
        using (var self=Process.GetCurrentProcess()) {
            foreach (var peer in Process.GetProcessesByName(self.ProcessName)) {
                using (peer) {
                    try {
                        if (peer.Id!=self.Id && peer.SessionId==self.SessionId &&
                            String.Equals(peer.MainModule.FileName,Application.ExecutablePath,StringComparison.OrdinalIgnoreCase))
                            AllowSetForegroundWindow(peer.Id);
                    } catch (Win32Exception) { } catch (InvalidOperationException) { }
                }
            }
        }
    }
    static bool Enter(Mutex mutex,int delay) {
        try { return mutex.WaitOne(delay); }
        catch (AbandonedMutexException) { return true; }
    }
    [STAThread]
    public static int Main(string[] args) {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        bool browser = Array.IndexOf(args, "--browser") >= 0;
        try {
            string name = @"Local\FakeLoc.Desktop.2." + WindowsIdentity.GetCurrent().User.Value;
            using (var activate = new EventWaitHandle(false, EventResetMode.AutoReset, name + ".Activate"))
            using (var open = new EventWaitHandle(false, EventResetMode.AutoReset, name + ".Browser"))
            using (var stopping = new EventWaitHandle(false, EventResetMode.ManualReset, name + ".Stopping"))
            using (var single = new Mutex(false, name)) {
                if (!Enter(single,0)) {
                    if (!stopping.WaitOne(0)) {
                        HandOffFocus();
                        (browser ? open : activate).Set();
                        if (!stopping.WaitOne(0)) return 0;
                    }
                    // A launch while shutdown is draining must not disappear into the old host.
                    if (!Enter(single,26000))
                        throw new InvalidOperationException("上一次会话仍在退出，请先核对设备，并关闭可能出现的提示窗口。");
                }
                try {
                    stopping.Reset();
                    using (var form = new Desktop(browser, activate, open)) {
                        form.FormClosing+=delegate { stopping.Set(); };
                        Application.Run(form);
                        return form.Result;
                    }
                } finally { single.ReleaseMutex(); }
            }
        } catch (Exception e) {
            MessageBox.Show(e.Message, "FakeLoc · 启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

// Job lifetime is bound to the desktop. A normal close always asks Python to
// finish queued operations, release its session and exit before closing the job.
internal sealed class BackendJob : IDisposable {
    [StructLayout(LayoutKind.Sequential)]
    private struct Limits {
        public long ProcessTime, JobTime;
        public uint Flags;
        public UIntPtr MinWorking, MaxWorking;
        public uint MaxProcesses;
        public UIntPtr Affinity;
        public uint Priority, Scheduling;
        public ulong Reads, Writes, Others, ReadBytes, WriteBytes, OtherBytes;
        public UIntPtr ProcessLimit, JobLimit, PeakProcess, PeakJob;
    }
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    private static extern IntPtr CreateJobObject(IntPtr security, string name);
    [DllImport("kernel32.dll",SetLastError=true)]
    private static extern bool SetInformationJobObject(IntPtr job, int infoClass, ref Limits limits, uint length);
    [DllImport("kernel32.dll",SetLastError=true)]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr handle);
    private IntPtr handle;

    public BackendJob() {
        handle = CreateJobObject(IntPtr.Zero,null);
        Limits limits = new Limits { Flags = 0x2000 }; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if (handle == IntPtr.Zero || !SetInformationJobObject(handle, 9, ref limits, (uint)Marshal.SizeOf(limits))) {
            int error = Marshal.GetLastWin32Error();
            Dispose();
            throw new Win32Exception(error);
        }
    }
    public void Attach(Process child) {
        if (!AssignProcessToJobObject(handle,child.Handle)) throw new Win32Exception();
    }
    public void Dispose() {
        if (handle != IntPtr.Zero) { CloseHandle(handle); handle = IntPtr.Zero; }
    }
}

internal sealed class Desktop : Form {
    const string Title = "FakeLoc 2.1";
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    readonly string ready = Path.Combine(Path.GetTempPath(), "FakeLoc-" + Guid.NewGuid().ToString("N") + ".url.txt");
    readonly EventWaitHandle activate, open;
    readonly System.Windows.Forms.Timer timer;
    readonly Label heading, message, address;
    readonly Button openButton, copyButton, closeButton;
    readonly Panel fallback, row;
    readonly bool browserOnly;
    Process server;
    BackendJob job;
    Uri endpoint;
    bool pendingBrowser, closing, done, errorShown;
    string lastError = "";
    Control view;
    NotifyIcon tray;
    ContextMenuStrip menu;
    readonly string hostKey=Guid.NewGuid().ToString("N")+Guid.NewGuid().ToString("N");
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr hwnd,int command);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr hwnd);
    const int WM_SYSCOMMAND=0x0112, SC_MINIMIZE=0xf020, SC_CLOSE=0xf060, SW_RESTORE=9;
    bool restoring, inTray, notified;
    int transition;
    FormWindowState previousState=FormWindowState.Normal;
    void ToTray() {
        if (inTray || restoring || closing || done || IsDisposed || !Visible) return;
        if (WindowState!=FormWindowState.Minimized) previousState=WindowState;
        inTray=true;
        Hide();
        if (!notified && tray!=null) {
            notified=true;
            tray.ShowBalloonTip(2400,Title,"会话仍在后台运行。单击托盘图标返回，右键可恢复定位并退出。",ToolTipIcon.Info);
        }
    }
    protected override void WndProc(ref Message m) {
        if (m.Msg==WM_SYSCOMMAND && (m.WParam.ToInt32() & 0xfff0)==SC_CLOSE && !done && Enabled) {
            // Defer close until the current native restore transaction has finished.
            if(!closing)BeginInvoke((Action)Close);
            return;
        }
        if (m.Msg==WM_SYSCOMMAND && (m.WParam.ToInt32() & 0xfff0)==SC_MINIMIZE &&
            tray!=null && !closing && !restoring && Visible) {
            // Hide a normal or maximized window before Windows makes it iconic.
            ToTray();
            return;
        }
        base.WndProc(ref m);
    }
    void WindowResized(object sender,EventArgs e) {
        if (restoring || inTray || closing || done || !Visible) return;
        if (WindowState!=FormWindowState.Minimized) {
            previousState=WindowState;
            return;
        }
        // Explorer can minimize the native HWND without SC_MINIMIZE.
        int ticket=++transition;
        BeginInvoke((Action)delegate {
            if (ticket==transition && !IsDisposed && WindowState==FormWindowState.Minimized) ToTray();
        });
    }
    void QueueShow() {
        if (!closing && !done && IsHandleCreated && !IsDisposed) BeginInvoke((Action)ShowMain);
    }
    void ShowMain(){
        if (closing || done || restoring || IsDisposed) return;
        ++transition;
        restoring=true;
        try {
            var target=previousState;
            inTray=false;
            if (!Visible) Show();
            // Setting WindowState alone can leave the native window minimized.
            if (IsIconic(Handle) || WindowState==FormWindowState.Minimized)
                ShowWindow(Handle,SW_RESTORE);
            if (WindowState!=target) WindowState=target;
            bool reachable=false;
            foreach (var screen in Screen.AllScreens) {
                var area=Rectangle.Intersect(screen.WorkingArea,new Rectangle(Left,Top,Width,40));
                if (area.Width>=120 && area.Height>=16) { reachable=true; break; }
            }
            if (!reachable && target==FormWindowState.Normal) {
                var area=Screen.FromPoint(Cursor.Position).WorkingArea;
                int w=Math.Min(Width,area.Width), h=Math.Min(Height,area.Height);
                Bounds=new Rectangle(area.Left+(area.Width-w)/2,area.Top+(area.Height-h)/2,w,h);
            }
            BringToFront();
            SetForegroundWindow(Handle);
            Activate();
            if (view!=null && view.CanFocus) view.Focus();
        } finally { restoring=false; }
    }
    public int Result { get; private set; }

    public Desktop(bool browser, EventWaitHandle activateEvent, EventWaitHandle openEvent) {
        SuspendLayout();
        browserOnly=browser;
        activate=activateEvent;
        open=openEvent;
        AutoScaleDimensions=new SizeF(96f,96f);
        AutoScaleMode=AutoScaleMode.Dpi;
        Text=Title;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.FromArgb(15,34,51);
        StartPosition=FormStartPosition.CenterScreen;
        MinimumSize=new Size(470,300);
        Size=new Size(570,315);
        KeyPreview=true;
        fallback=new Panel { Dock=DockStyle.Fill };
        heading=Line(16f,true,Color.White,24,22,48);
        message=Line(10f,false,Color.FromArgb(201,215,228),26,78,56);
        address=Line(10f,false,Color.FromArgb(87,224,190),26,137,34);
        heading.Text=Title;
        message.Text="正在启动本机控制台…";
        row=new Panel { Height=67,Dock=DockStyle.Bottom };
        openButton=ActionButton("浏览器打开",24,123,delegate { Browse(); });
        copyButton=ActionButton("复制地址",156,112,delegate {
            if (endpoint==null) return;
            try { Clipboard.SetText(endpoint.AbsoluteUri); copyButton.Text="已复制"; }
            catch { message.Text="剪贴板正忙，请稍后重试。"; }
        });
        closeButton=ActionButton("结束并退出",277,121,delegate { Close(); });
        openButton.Visible=copyButton.Visible=false;
        row.Controls.AddRange(new Control[]{openButton,copyButton,closeButton});
        fallback.Controls.AddRange(new Control[]{heading,message,address,row});
        Controls.Add(fallback);
        timer=new System.Windows.Forms.Timer { Interval=250 };
        tray=new NotifyIcon {Icon=Icon,Text=Title,Visible=true};
        menu=new ContextMenuStrip();
        menu.Items.Add("打开 FakeLoc", null, delegate { QueueShow(); });
        menu.Items.Add("在浏览器打开", null, delegate { Browse(); });
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("恢复定位并退出", null, delegate { if (!closing) BeginInvoke((Action)Close); });
        tray.ContextMenuStrip=menu;
        tray.MouseClick+=delegate(object sender,MouseEventArgs e) { if (e.Button==MouseButtons.Left) QueueShow(); };
        tray.DoubleClick+=delegate { QueueShow(); };
        tray.BalloonTipClicked+=delegate { QueueShow(); };
        Resize+=WindowResized;
        timer.Tick+=OnTick;
        Shown+=OnStart;
        FormClosing+=OnClose;
        FormClosed+=delegate { timer.Stop(); };
        ResumeLayout(true);
    }
    Label Line(float size,bool bold,Color color,int x,int y,int height) {
        return new Label {
            TextAlign=ContentAlignment.MiddleLeft, AutoEllipsis=true, UseMnemonic=false,
            Location=new Point(x,y), Size=new Size(ClientSize.Width-48,height),
            Anchor=AnchorStyles.Left|AnchorStyles.Right|AnchorStyles.Top, ForeColor=color,
            Font=new Font("Microsoft YaHei UI",size,bold ? FontStyle.Bold : FontStyle.Regular)
        };
    }
    Button ActionButton(string caption,int x,int width,EventHandler click) {
        var button=new Button {
            Text=caption,Location=new Point(x,0),Size=new Size(width,39), FlatStyle=FlatStyle.Flat,
            ForeColor=Color.White,BackColor=Color.FromArgb(35,77,94),
            Font=new Font("Microsoft YaHei UI",9.5f), Cursor=Cursors.Hand
        };
        button.FlatAppearance.BorderSize=0;
        button.Click+=click;
        return button;
    }
    void OnTick(object sender,EventArgs e) {
        if (closing || done) return;
        if (activate.WaitOne(0)) ShowMain();
        if (open.WaitOne(0)) {
            if (endpoint!=null) Browse();
            else pendingBrowser=true;
        }
        if (server!=null && server.HasExited && endpoint!=null && !errorShown)
            Error("本机服务已停止。若刚才在模拟，请在手机上核对定位。关闭窗口后可重新启动。");
    }

    async void OnStart(object sender,EventArgs args) {
        try {
            string py=Path.Combine(Root,@"python\python.exe"), script=Path.Combine(Root,@"app\fakelocd.py");
            if (!File.Exists(py) || !File.Exists(script))
                throw new FileNotFoundException("组件不完整。请完整解压 ZIP 到新的本地文件夹，再启动 FakeLoc.exe。");
            job=new BackendJob();
            var info=new ProcessStartInfo(py,"-u \"" + script + "\" --desktop --port 0 --ready-file \"" + ready + "\"") {
                WorkingDirectory=Root,UseShellExecute=false,CreateNoWindow=true,
                RedirectStandardError=true,RedirectStandardOutput=true,
                StandardErrorEncoding=Encoding.UTF8,StandardOutputEncoding=Encoding.UTF8
            };
            info.EnvironmentVariables["FAKELOC_HOST_KEY"]=hostKey;
            server=new Process { StartInfo=info };
            server.ErrorDataReceived+=delegate(object s, DataReceivedEventArgs data) {
                if (!String.IsNullOrWhiteSpace(data.Data)) lastError=data.Data;
            };
            if (!server.Start()) throw new InvalidOperationException("本机服务未启动。");
            try { job.Attach(server); }
            catch { if (!server.HasExited) server.Kill(); throw; }
            server.BeginErrorReadLine();
            server.BeginOutputReadLine();
            timer.Start();
            var watch=Stopwatch.StartNew();
            while (endpoint==null && !closing) {
                if (server.HasExited)
                    throw new InvalidOperationException("本机服务启动失败。"+lastError);
                if (watch.Elapsed.TotalSeconds>35)
                    throw new TimeoutException("启动超时，请关闭后重试，并检查便携包是否解压完整。");
                if (File.Exists(ready)) {
                    try {
                        string s=File.ReadAllText(ready,Encoding.UTF8).Trim();
                        Uri url;
                        if (Uri.TryCreate(s,UriKind.Absolute,out url) && url.Scheme=="http" &&
                            url.Host=="127.0.0.1" && url.Port>0 && url.UserInfo=="") endpoint=url;
                    } catch (IOException) { }
                }
                if (endpoint==null) await Task.Delay(80);
            }
            if (closing) return;
            DeleteReadyFile();
            address.Text=endpoint.AbsoluteUri;
            message.Text="正在打开桌面窗口…";
            if (browserOnly) { Fallback(null); return; }
            if (pendingBrowser) Browse();
            try { await Embed(); }
            catch (Exception e) { if (!closing && !errorShown) Fallback(e); }
        } catch(Exception e) {
            if (!closing) Error(e.Message);
        }
    }
    async Task Embed() {
        string profile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                    "fakeloc","webview2");
        CoreWebView2Environment.SetLoaderDllFolderPath(Path.Combine(Root,@"app\desktop"));
        var env=await CoreWebView2Environment.CreateAsync(null,profile);
        if (closing || errorShown) return;
        var panel=new WebView2 { Dock=DockStyle.Fill, DefaultBackgroundColor=BackColor, AllowExternalDrop=false };
        view=panel;
        Controls.Add(panel);
        await panel.EnsureCoreWebView2Async(env);
        if (closing || errorShown) return;
        var core=panel.CoreWebView2;
        core.Settings.IsStatusBarEnabled=false;
        core.WebMessageReceived+=delegate(object sender,CoreWebView2WebMessageReceivedEventArgs args) {
            if (closing || tray==null) return;
            try {
                string label=args.TryGetWebMessageAsString();
                if(label.Length<36)tray.Text=Title+" · "+label;
            } catch(Exception) { }
        };
        core.NavigationStarting+=delegate(object s,CoreWebView2NavigationStartingEventArgs e) {
            Uri target;
            if (Uri.TryCreate(e.Uri,UriKind.Absolute,out target) && target.Scheme==endpoint.Scheme &&
                target.Host==endpoint.Host && target.Port==endpoint.Port) return;
            if (e.Uri.StartsWith("blob:" + endpoint.GetLeftPart(UriPartial.Authority) + "/",StringComparison.Ordinal)) return;
            e.Cancel=true;
            if (e.IsUserInitiated) External(target);
        };
        core.NewWindowRequested+=delegate(object s,CoreWebView2NewWindowRequestedEventArgs e) {
            e.Handled=true;
            Uri target;
            if (e.IsUserInitiated && Uri.TryCreate(e.Uri,UriKind.Absolute,out target)) External(target);
        };
        core.DownloadStarting+=OnDownload;
        core.WindowCloseRequested+=delegate { BeginInvoke((Action)Close); };
        core.ProcessFailed+=delegate(object sender,CoreWebView2ProcessFailedEventArgs e) {
            if (closing || errorShown) return;
            if (e.ProcessFailedKind==CoreWebView2ProcessFailedKind.BrowserProcessExited ||
                e.ProcessFailedKind==CoreWebView2ProcessFailedKind.RenderProcessExited)
                BeginInvoke((Action)delegate { if (!closing && !errorShown) Fallback(new Exception("桌面组件已停止。")); });
        };
        var area=Screen.FromControl(this).WorkingArea;
        float dpi=Math.Max(1f,CurrentAutoScaleDimensions.Width/96f);
        Size=new Size(Math.Min((int)(1450*dpi),area.Width),Math.Min((int)(950*dpi),area.Height));
        CenterToScreen();
        panel.BringToFront();
        fallback.Visible=false;
        core.Navigate(endpoint.AbsoluteUri);
        panel.Focus();
    }
    void OnDownload(object sender,CoreWebView2DownloadStartingEventArgs e) {
        e.Handled=true;
        var deferral=e.GetDeferral();
        BeginInvoke((Action)delegate {
            try {
                if (closing) { e.Cancel=true; return; }
                using (var dialog=new SaveFileDialog()) {
                    string name=Path.GetFileName(e.ResultFilePath);
                    dialog.Title="导出文件";
                    dialog.FileName=name;
                    dialog.DefaultExt=Path.GetExtension(name).TrimStart('.');
                    dialog.OverwritePrompt=true;
                    dialog.RestoreDirectory=true;
                    if (dialog.ShowDialog(this)==DialogResult.OK) e.ResultFilePath=dialog.FileName;
                    else e.Cancel=true;
                }
            } catch { e.Cancel=true; }
            finally { deferral.Complete(); }
        });
    }
    void Fallback(Exception problem) {
        Compact();
        heading.Text="FakeLoc 2.1   /   浏览器模式";
        message.Text=problem==null ? "控制台运行中。使用期间请保持此窗口打开。" :
            "桌面组件不可用，已切换到浏览器。请保持此窗口打开，并检查 WebView2 Runtime。";
        openButton.Visible=copyButton.Visible=true;
        Browse();
    }
    void Compact() {
        if (view!=null) { view.Dispose(); view=null; }
        fallback.Visible=true;
        fallback.BringToFront();
        WindowState=FormWindowState.Normal;
        Size=MinimumSize.Width>560 ? new Size(MinimumSize.Width+140,MinimumSize.Height+22) : new Size(570,315);
        CenterToScreen();
    }
    void External(Uri url) {
        if (url==null || url.Scheme!="https") return;
        try { Process.Start(new ProcessStartInfo(url.AbsoluteUri){UseShellExecute=true}); }
        catch { MessageBox.Show(this,"无法打开外部链接。",Title); }
    }
    void Browse() {
        if (endpoint==null || closing || errorShown) return;
        try { Process.Start(new ProcessStartInfo(endpoint.AbsoluteUri){UseShellExecute=true}); }
        catch { MessageBox.Show(this,"请手动在浏览器打开 " + endpoint.AbsoluteUri,Title); }
    }
    void Error(string text) {
        Result=1;
        errorShown=true;
        timer.Start();
        Compact();
        ShowMain();
        heading.Text="FakeLoc 2.1   /   服务异常";
        message.Text=text;
        address.Text="";
        openButton.Visible=copyButton.Visible=false;
    }
    string Shutdown(Uri url) {
        try {
            var request=(HttpWebRequest)WebRequest.Create(new Uri(url,"/api/shutdown"));
            request.Method="POST";
            request.Headers["X-FakeLoc"]=hostKey;
            request.ContentType="application/json";
            request.ContentLength=2;
            request.Proxy=null;
            request.AllowAutoRedirect=false;
            request.KeepAlive=false;
            request.Timeout=request.ReadWriteTimeout=20000;
            request.ServicePoint.Expect100Continue=false;
            using (var data=request.GetRequestStream()) data.Write(new byte[]{123,125},0,2);
            using (var response=request.GetResponse())
            using (var input=new StreamReader(response.GetResponseStream(),Encoding.UTF8)) {
                var result=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(input.ReadToEnd());
                object ok,err;
                if (result!=null && result.TryGetValue("ok",out ok) && true.Equals(ok)) return null;
                if (result!=null && result.TryGetValue("error",out err)) return Convert.ToString(err);
            }
        } catch (Exception e) { return e.Message; }
        return "本机服务未确认恢复结果。";
    }
    async void OnClose(object sender,FormClosingEventArgs args) {
        if (done) return;
        args.Cancel=true;
        if (closing) return;
        closing=true;
        timer.Stop();
        string failure=null;
        try {
            bool active=server!=null && !server.HasExited;
            if (active && endpoint!=null) {
                Text="FakeLoc · 正在结束会话，请保留 USB 连接";
                Compact();
                if (!Visible) Show();
                heading.Text="正在结束会话";
                message.Text="正在停止播放并释放设备连接。请保持数据线连接，完成后窗口会自动关闭。";
                address.Text="";
                row.Visible=false;
                failure=await Task.Run(()=>Shutdown(endpoint));
                bool stopped=await Task.Run(()=>server.WaitForExit(4000));
                if (!stopped && failure==null) failure="本机服务未及时退出。";
            } else if (!active && endpoint!=null && !errorShown) {
                failure="本机服务已断开。";
            }
        } catch (Exception e) { failure=e.Message; }
        finally {
            if (job!=null) job.Dispose();
            if (server!=null) server.Dispose();
            DeleteReadyFile();
            if (failure!=null) {
                Result=1;
                MessageBox.Show(this,failure + "\n\n未确认设备状态。若曾连接手机，请在手机地图中核对定位，必要时重连后再次恢复。",
                    Title,MessageBoxButtons.OK,MessageBoxIcon.Warning);
            }
            done=true;
            BeginInvoke((Action)Close);
        }
    }
    void DeleteReadyFile() {
        try { File.Delete(ready); } catch { }
    }
    protected override void Dispose(bool disposing) {
        if (disposing) {
            if (timer!=null) timer.Dispose();
            if (tray!=null) {tray.Visible=false;tray.Dispose();tray=null;}
            if (menu!=null) {menu.Dispose();menu=null;}
            if (job!=null) job.Dispose();
            DeleteReadyFile();
        }
        base.Dispose(disposing);
    }
}
