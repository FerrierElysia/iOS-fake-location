using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Threading;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Collections.Generic;

[assembly: AssemblyTitle("FakeLoc 安装程序")]
[assembly: AssemblyProduct("FakeLoc")]
[assembly: AssemblyVersion("2.1.1.0")]
[assembly: AssemblyFileVersion("2.1.1.0")]

internal sealed class Setup:Form {
    const string VersionLabel="2.1.1";
    const string Digest="@@DIGEST@@";
    const string OldDesktop="e9226cf67cf32fc3f72467019a6d24160b8267edf6109c8e44836b2ddfd36fbe";
    static string Hash(Stream input) {
        using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(input)).Replace("-","").ToLowerInvariant();
    }
    static bool HasFiles(string path) {
        using(var e=Directory.EnumerateFileSystemEntries(path).GetEnumerator())return e.MoveNext();
    }
    static bool Same(string a,string b) {return String.Equals(a,b,StringComparison.OrdinalIgnoreCase);}
    static string Available(string path) {
        string proposed=path;
        for(int i=2;File.Exists(proposed)||Directory.Exists(proposed);i++) proposed=path+" ("+i+")";
        return proposed;
    }
    static string Suggested(string folder) {
        if(Directory.GetParent(folder)==null || HasFiles(folder))
            return Available(Path.Combine(folder,"FakeLoc "+VersionLabel));
        return folder;
    }
    static string Destination(string input) {
        string path=Environment.ExpandEnvironmentVariables(input.Trim().Trim('"'));
        if(path.Length<3 || !Char.IsLetter(path[0]) || path[1]!=':' || (path[2]!='\\' && path[2]!='/'))
            throw new IOException(@"请输入完整的本地目录，例如 D:\应用\FakeLoc。");
        foreach(var part in path.Substring(3).Split('\\','/')) {
            if(part.EndsWith(".") || part.EndsWith(" ") || part.IndexOfAny(Path.GetInvalidFileNameChars())>=0)
                throw new IOException("目录名不合法。请使用“浏览…”选择目录。");
        }
        path=Path.GetFullPath(path);
        if(Directory.GetParent(path)==null)
            throw new IOException("请选择磁盘中的独立文件夹，或使用“浏览…”选择磁盘。");
        path=path.TrimEnd('\\');
        if(!Directory.Exists(Path.GetPathRoot(path)))throw new IOException("磁盘不可用，请检查盘符。");
        if(File.Exists(path))throw new IOException("安装位置是一个文件，请选择其他文件夹。");
        if(Directory.Exists(path)) {
            if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)
                throw new IOException("请直接选择目标目录，不要使用目录链接。");
            if(HasFiles(path))throw new IOException("此目录已有文件。请指定新目录或空目录，也可点“浏览…”自动建议子目录。");
        }
        return path;
    }
    static bool OwnLink(dynamic shortcut,string exe) {
        try {
            string old=shortcut.TargetPath;
            if(!String.IsNullOrEmpty(shortcut.Arguments) || shortcut.Description!="FakeLoc 2.1 · 路线工作台" ||
               !Same(Path.GetFileName(old),"FakeLoc.exe") || !File.Exists(old) ||
               !Same(Path.GetDirectoryName(old),shortcut.WorkingDirectory))return false;
            using(var f=File.OpenRead(old))using(var g=File.OpenRead(exe)) {
                string previous=Hash(f);
                return previous==OldDesktop||previous==Hash(g);
            }
        } catch { return false; }
    }
    static void Shortcut(string desk,string exe) {
        Directory.CreateDirectory(desk);
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        string link=Path.Combine(desk,"FakeLoc 2.1.lnk");
        if(File.Exists(link) && !OwnLink(shell.CreateShortcut(link),exe)) {
            var stem=Path.Combine(desk,"FakeLoc "+VersionLabel);
            link=stem+".lnk";
            for(int i=2;File.Exists(link) && !OwnLink(shell.CreateShortcut(link),exe);i++)link=stem+" ("+i+").lnk";
        }
        dynamic l=shell.CreateShortcut(link);
        l.TargetPath=exe;
        l.WorkingDirectory=Path.GetDirectoryName(exe);
        l.WindowStyle=1;
        l.IconLocation=exe+",0";
        l.Description="FakeLoc 2.1 · 路线工作台";
        l.Save();
        dynamic check=shell.CreateShortcut(link);
        if(!File.Exists(link)||!Same(check.TargetPath,exe)||!Same(check.WorkingDirectory,Path.GetDirectoryName(exe)))
            throw new IOException("快捷方式指向异常。");
    }
    static string Unpack(string input,Action<int> progress) {
        string path=Destination(input);
        using(Stream zip=Assembly.GetExecutingAssembly().GetManifestResourceStream("Portable.zip")){
            if(Hash(zip)!=Digest)throw new IOException("安装数据校验失败，请重新下载。");
            zip.Position=0;
            using(var z=new ZipArchive(zip,ZipArchiveMode.Read,false,Encoding.UTF8)){
                var root=path+"\\";
                long size=0;
                foreach(var entry in z.Entries) {
                    var dst=Path.GetFullPath(Path.Combine(root,entry.FullName));
                    if(!dst.StartsWith(root,StringComparison.OrdinalIgnoreCase))throw new IOException("文件路径无效。");
                    if(dst.Length>=260 || Path.GetDirectoryName(dst).Length>=248)
                        throw new PathTooLongException();
                    size+=entry.Length;
                }
                if(new DriveInfo(Path.GetPathRoot(path)).AvailableFreeSpace<size+16L*1024*1024)
                    throw new IOException("所选磁盘空间不足，请选择其他磁盘。");
                Directory.CreateDirectory(path);
                if(HasFiles(path))throw new IOException("目录内容已变化，请重新选择空目录。");
                var madeFiles=new List<string>();
                var madeDirs=new List<string>();
                try{
                    int i=0;
                    foreach(ZipArchiveEntry e in z.Entries){
                        string dst=Path.GetFullPath(Path.Combine(root,e.FullName));
                        bool dir=e.FullName.EndsWith("/");
                        string parent=dir?dst.TrimEnd('\\'):Path.GetDirectoryName(dst);
                        var missing=new Stack<string>();
                        for(string d=parent;!Same(d,path);d=Path.GetDirectoryName(d)) {
                            if(Directory.Exists(d)) {
                                if((File.GetAttributes(d)&FileAttributes.ReparsePoint)!=0)
                                    throw new IOException("发现目录链接，请更换安装目录。");
                                continue;
                            }
                            missing.Push(d);
                        }
                        while(missing.Count!=0) {
                            var d=missing.Pop();
                            Directory.CreateDirectory(d);madeDirs.Add(d);
                        }
                        if(!dir) {
                            using(Stream source=e.Open())using(var output=new FileStream(dst,FileMode.CreateNew,FileAccess.Write)) {
                                madeFiles.Add(dst);
                                source.CopyTo(output);
                                if(output.Length!=e.Length)throw new IOException("文件写入不完整。");
                            }
                        }
                        if(++i%60==0)progress(95*i/z.Entries.Count);
                    }
                }catch {
                    // Only remove files created by this installation. Never recursively remove a chosen directory.
                    foreach(string f in madeFiles)try{File.Delete(f);}catch{}
                    for(int j=madeDirs.Count-1;j>=0;--j)try{Directory.Delete(madeDirs[j],false);}catch{}
                    throw;
                }
            }
        }
        return Path.Combine(path,"FakeLoc.exe");
    }

    static readonly Color Ink=Color.FromArgb(17,39,67),Blue=Color.FromArgb(27,83,201);
    readonly TextBox location=new TextBox {Left=28,Top=149,Width=459,TabIndex=0,MaxLength=1024};
    readonly Button browse=new Button {Left=498,Top=145,Width=96,Height=34,Text="浏览…",TabIndex=1};
    readonly Button reset=new Button {Left=487,Top=104,Width=113,Height=33,Text="恢复默认位置",TabIndex=2};
    readonly Label notice=new Label {Left=28,Top=191,Width=566,Height=64,AutoEllipsis=true,UseMnemonic=false};
    readonly ProgressBar bar=new ProgressBar {Left=28,Top=264,Width=566,Height=8};
    readonly Button next=new Button {Left=394,Top=292,Width=200,Height=45,Text="安装并创建桌面图标",TabIndex=3};
    readonly Button cancel=new Button {Left=285,Top=292,Width=98,Height=45,Text="取消",TabIndex=4};
    readonly string defaultFolder,desktop;
    bool working;
    string exe;
    static bool AlreadyRunning() {
        System.Threading.Mutex peer;
        if(!System.Threading.Mutex.TryOpenExisting(@"Local\FakeLoc.Desktop.2."+WindowsIdentity.GetCurrent().User.Value,out peer))return false;
        peer.Dispose();return true;
    }
    static void ButtonStyle(Button b,Color fg,Color bg,bool border) {
        b.FlatStyle=FlatStyle.Flat;b.Cursor=Cursors.Hand;b.ForeColor=fg;b.BackColor=bg;
        b.FlatAppearance.BorderColor=Color.FromArgb(192,208,227);
        b.FlatAppearance.BorderSize=border?1:0;
        b.UseVisualStyleBackColor=false;
    }
    void Info(string s,bool problem) {
        notice.Text=s;
        notice.ForeColor=problem?Color.FromArgb(164,56,32):Color.FromArgb(67,90,117);
    }
    void Hint(){
        Info("可以输入新路径或选择空文件夹。若选择已有文件的目录，将建议独立子目录。\n只更新 FakeLoc 的标准桌面快捷方式。旧版文件和个人路线均保留。",false);
    }
    void Choose(string folder) {
        location.Text=Suggested(folder);
        location.SelectionStart=location.TextLength;
        location.ScrollToCaret();
    }
    void Pick(object sender,EventArgs args) {
        try {
            using(var dialog=new FolderBrowserDialog()){
                dialog.Description="请选择安装目录。选择磁盘或非空目录时，将建议新的 FakeLoc 子目录。";
                dialog.ShowNewFolderButton=true;
                var path=location.Text.Trim();
                if(Directory.Exists(path))dialog.SelectedPath=path;
                else if(Path.IsPathRooted(path)&&Directory.Exists(Path.GetDirectoryName(path)))dialog.SelectedPath=Path.GetDirectoryName(path);
                if(dialog.ShowDialog(this)==DialogResult.OK)Choose(dialog.SelectedPath);
            }
        }catch(Exception e){Info("无法使用此文件夹，请重新选择。\n"+e.Message,true);}
    }
    async void InstallOrLaunch(object sender,EventArgs args) {
        if(working)return;
        try {
            if(exe!=null){
                if(AlreadyRunning()){Info("请先在旧版托盘菜单中结束会话并退出，然后再点“打开 FakeLoc”。",true);return;}
                Process.Start(new ProcessStartInfo(exe){UseShellExecute=true,WorkingDirectory=Path.GetDirectoryName(exe)});
                Close();return;
            }
            string requested=location.Text;
            working=true;
            next.Enabled=cancel.Enabled=browse.Enabled=reset.Enabled=false;
            location.ReadOnly=true;bar.Value=0;
            Info("正在校验安装包并写入文件，请保持窗口打开…",false);
            exe=await Task.Run(()=>Unpack(requested,x=>BeginInvoke((Action)delegate{bar.Value=x;})));
            location.Text=Path.GetDirectoryName(exe);
            next.Text="打开 FakeLoc";cancel.Text="完成";bar.Value=100;
            try{
                Shortcut(desktop,exe);
                Info("安装完成，桌面快捷方式已就绪。\n"+(AlreadyRunning()?"请先退出正在运行的旧版，再打开新版本。":"点击“打开 FakeLoc”立即使用，或点击“完成”稍后启动。"),false);
            }catch(Exception e){
                Info("程序已安装，未能确认桌面快捷方式。可从上方目录运行 FakeLoc.exe。\n"+e.Message,true);
            }
        }catch (PathTooLongException) {Info("所选目录太长，无法放下所有组件。请改用较短的安装路径。",true);}
        catch (UnauthorizedAccessException) {Info("没有该位置的写入权限。请改用当前用户可写的文件夹。",true);}
        catch (Exception e) {Info((exe==null?"安装未完成。":"启动未完成。")+e.Message,true);}
        finally {
            working=false;next.Enabled=cancel.Enabled=true;
            browse.Enabled=reset.Enabled=exe==null;location.ReadOnly=exe!=null;
        }
    }
    Setup(string defaultRoot,string desk) {
        SuspendLayout();
        desktop=desk;
        defaultFolder=Path.Combine(defaultRoot,VersionLabel);
        Font=new Font("Microsoft YaHei UI",10f);
        AutoScaleDimensions=new SizeF(96,96);AutoScaleMode=AutoScaleMode.Dpi;
        Text="FakeLoc "+VersionLabel+" 安装程序";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.White;ForeColor=Ink;
        ClientSize=new Size(622,362);StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
        var head=new Panel{BackColor=Ink,Left=0,Top=0,Width=622,Height=89};
        head.Controls.Add(new Label{Left=25,Top=17,Width=315,Height=52,Text="FakeLoc  2.1.1",ForeColor=Color.White,Font=new Font("Segoe UI",22,FontStyle.Bold)});
        head.Controls.Add(new Label{Left=350,Top=32,Width=242,Height=34,Text="Windows x64   /   当前用户",Font=new Font("Microsoft YaHei UI",10f),TextAlign=ContentAlignment.TopRight,ForeColor=Color.FromArgb(181,221,245)});
        ButtonStyle(next,Color.White,Blue,false);ButtonStyle(browse,Blue,Color.FromArgb(239,245,255),true);
        ButtonStyle(cancel,Ink,Color.White,true);ButtonStyle(reset,Blue,Color.White,false);
        var label=new Label{Left=25,Top=108,Width=210,Height=31,Text="安装目录",Font=new Font(Font,FontStyle.Bold)};
        foreach(var c in new Control[]{location,browse,reset,notice,bar,cancel,next})c.Font=Font;
        Controls.AddRange(new Control[]{head,label,location,browse,reset,notice,bar,cancel,next});
        location.TextChanged+=delegate{if(!working && exe==null)Hint();};
        location.Text=Available(defaultFolder);
        browse.Click+=Pick;
        reset.Click+=delegate{location.Text=Available(defaultFolder);Hint();};
        cancel.Click+=delegate{if(!working)Close();};
        FormClosing+=delegate(object o,FormClosingEventArgs e){e.Cancel=working;};
        next.Click+=InstallOrLaunch;
        AcceptButton=next;CancelButton=cancel;
        ResumeLayout(true);
    }
    [STAThread]static int Main(string[] args){
        if(!Environment.Is64BitOperatingSystem)return 2;
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
        using(var setup=new Setup(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","FakeLoc"),
            Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory)))Application.Run(setup);
        return 0;
    }
}
