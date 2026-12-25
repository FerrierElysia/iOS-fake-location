using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Diagnostics;
class Verify {
    static Form form;
    static Type setup;
    static int result=1;
    static string root,desktop,shot,oldExe;
    static T Get<T>(string name) {return (T)setup.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(form);}
    static void Require(bool ok,string s){if(!ok)throw new Exception(s);}
    static void Choose(string selected) {
        setup.GetMethod("Choose",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(form,new object[]{selected});
    }
    static void Capture(string path){
        using(var bmp=new Bitmap(form.ClientSize.Width,form.ClientSize.Height)){
            using(var canvas=Graphics.FromImage(bmp)) {
                canvas.Clear(form.BackColor);
                foreach(Control c in form.Controls)if(c.Visible){
                    using(var image=new Bitmap(c.Width,c.Height)){
                        c.DrawToBitmap(image,new Rectangle(Point.Empty,image.Size));canvas.DrawImageUnscaled(image,c.Left,c.Top);
                    }
                }
            }
            bmp.Save(path,System.Drawing.Imaging.ImageFormat.Png);
        }
    }
    static void TestLink(string exe,string link){
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic l=shell.CreateShortcut(link);
        Require(File.Exists(link) && l.TargetPath==exe && l.WorkingDirectory==Path.GetDirectoryName(exe) && l.WindowStyle==1,"link target or state");
    }
    static void OldLink(string exe,string link,string description){
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic l=shell.CreateShortcut(link);
        l.TargetPath=exe;l.WorkingDirectory=Path.GetDirectoryName(exe);l.WindowStyle=1;l.Description=description;l.Save();
    }
    static async void Test(object sender,EventArgs e) {
        try {
            var location=Get<TextBox>("location");
            var next=Get<Button>("next");
            var reset=Get<Button>("reset");
            var browse=Get<Button>("browse");
            var notice=Get<Label>("notice");
            string def=location.Text;
            Require(def==Path.Combine(root,"默认","2.1.1"),"default location");
            Require(browse.Visible&&reset.Visible&&!location.ReadOnly,"custom selection controls");
            location.Text=@"D:\应用程序\FakeLoc 2.1.1";
            next.Focus();
            await Task.Delay(120);
            using(var g=form.CreateGraphics())Console.WriteLine("DPI "+g.DpiX+" client "+form.ClientSize+" scale "+form.AutoScaleDimensions+" working "+Screen.PrimaryScreen.WorkingArea.Size);
            foreach(Control control in form.Controls) {
                Require(form.ClientRectangle.Contains(control.Bounds),control.GetType().Name+" "+control.Bounds+" crosses form edge");
                if(control is Panel)foreach(Control child in control.Controls) {
                    Console.WriteLine("Heading child: "+child.Bounds+" in "+control.ClientSize);
                    Require(control.ClientRectangle.Contains(child.Bounds),"heading child exceeds bounds");
                }
            }
            Capture(shot);
            reset.PerformClick();
            Require(location.Text==def,"reset");
            string nonempty=Path.Combine(root,"已有资料");
            Directory.CreateDirectory(nonempty);
            string sentinel=Path.Combine(nonempty,"keep.txt");
            File.WriteAllText(sentinel,"keep");
            foreach(string bad in new string[]{"", "relative",Path.GetPathRoot(root),sentinel,nonempty,Path.Combine(root,"invalid?folder")}) {
                location.Text=bad;
                next.PerformClick();
                for(int i=0;i<100&&!next.Enabled;i++) await Task.Delay(30);
                Require(next.Enabled&&Get<string>("exe")==null&&notice.ForeColor.R>130&&!location.ReadOnly,"invalid destination should not install");
            }
            Require(File.ReadAllText(sentinel)=="keep"&&Directory.GetFileSystemEntries(nonempty).Length==1,"non-empty folder changed");
            Choose(nonempty);
            Require(location.Text==Path.Combine(nonempty,"FakeLoc 2.1.1"),"suggestion for non-empty folder");
            string target=Path.Combine(root,"自选 位置","位置 A");
            Directory.CreateDirectory(target);
            Choose(target);
            Require(location.Text==target,"empty folder should be exact");
            Directory.CreateDirectory(desktop);
            string link=Path.Combine(desktop,"FakeLoc 2.1.lnk");
            if(oldExe!="")OldLink(oldExe,link,"FakeLoc 2.1 · 路线工作台");
            next.PerformClick();
            Require(!next.Enabled&&location.ReadOnly&&!reset.Enabled&&!browse.Enabled,"lock while working");
            for(int i=0;i<1600&&!next.Enabled;i++)await Task.Delay(50);
            string exe=Path.Combine(target,"FakeLoc.exe");
            Require(File.Exists(exe) && exe==Get<string>("exe") && next.Text=="打开 FakeLoc","actual installation: "+notice.Text);
            Require(Get<ProgressBar>("bar").Value==100,"progress");
            TestLink(exe,link);
            Console.WriteLine("PASS chosen empty folder, exact path, default reset, invalid/non-empty rejected, desktop link verified");
            if(oldExe!="")Console.WriteLine("PASS original shortcut migrated, previous version preserved");
            string other=Path.Combine(root,"其他桌面");
            Directory.CreateDirectory(other);
            string custom=Path.Combine(other,"FakeLoc 2.1.lnk");
            OldLink(exe,custom,"keep-custom");
            var before=File.ReadAllBytes(custom);
            setup.GetMethod("Shortcut",BindingFlags.NonPublic|BindingFlags.Static).Invoke(null,new object[]{other,exe});
            Require(Convert.ToBase64String(before)==Convert.ToBase64String(File.ReadAllBytes(custom)),"custom link was changed");
            TestLink(exe,Path.Combine(other,"FakeLoc 2.1.1.lnk"));
            string nested=Path.Combine(root,"新目录","下层","FakeLoc");
            string second=(string)setup.GetMethod("Unpack",BindingFlags.NonPublic|BindingFlags.Static).Invoke(null,new object[]{nested,(Action<int>)(x=>{})});
            Require(File.Exists(second)&&Path.GetDirectoryName(second)==nested,"missing nested target");
            Console.WriteLine("PASS custom shortcut preserved, alternate shortcut created, new nested directory created");
            result=0;
        } catch(Exception exc) {Console.WriteLine(exc);}
        finally{form.Close();}
    }
    [STAThread]static int Main(string[] args){
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
        setup=Assembly.LoadFrom(args[0]).GetType("Setup");
        root=args[1];desktop=Path.Combine(root,"桌面");shot=args[2];oldExe=args[3];
        form=(Form)Activator.CreateInstance(setup,BindingFlags.NonPublic|BindingFlags.Instance,null,new object[]{Path.Combine(root,"默认"),desktop},null);
        form.StartPosition=FormStartPosition.Manual;
        form.Location=new Point(-20000,-20000);
        form.ShowInTaskbar=false;
        form.Shown+=Test;
        Application.Run(form);
        return result;
    }
}
