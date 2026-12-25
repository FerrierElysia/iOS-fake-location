// Rebuilds the original desktop application icon without network assets.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

class IconSource {
    static byte[] Render(int size) {
        using (var image = new Bitmap(size, size, PixelFormat.Format32bppArgb))
        using (var g = Graphics.FromImage(image))
        using (var dark = new SolidBrush(Color.FromArgb(15,34,51)))
        using (var accent = new SolidBrush(Color.FromArgb(62,223,182)))
        using (var path = new GraphicsPath())
        using (var ring = new Pen(Color.White, 4))
        using (var buffer = new MemoryStream()) {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.ScaleTransform(size/64f, size/64f);
            path.AddArc(2, 2, 26, 26, 180, 90);
            path.AddArc(36, 2, 26, 26, 270, 90);
            path.AddArc(36, 36, 26, 26, 0, 90);
            path.AddArc(2, 36, 26, 26, 90, 90);
            path.CloseFigure();
            g.FillPath(dark, path);
            g.DrawEllipse(ring, 16, 16, 32, 32);
            var needle = new PointF[]{new PointF(53,11),new PointF(37,49),new PointF(30,34),new PointF(15,27)};
            g.FillPolygon(accent,needle);
            image.Save(buffer,ImageFormat.Png);
            return buffer.ToArray();
        }
    }

    public static void Main() {
        File.WriteAllBytes("Mobile.png",Render(512));
        int[] sizes = {16,24,32,48,64,128,256};
        using (var file = new BinaryWriter(File.Create("FakeLoc.ico"))) {
            file.Write((short)0); file.Write((short)1); file.Write((short)sizes.Length);
            int offset=6+16*sizes.Length;
            var images = Array.ConvertAll(sizes,Render);
            for(int i=0;i<sizes.Length;i++) {
                file.Write((byte)sizes[i]); file.Write((byte)sizes[i]); file.Write((short)0);
                file.Write((short)1); file.Write((short)32); file.Write(images[i].Length);
                file.Write(offset); offset+=images[i].Length;
            }
            foreach(var img in images) file.Write(img);
        }
    }
}
