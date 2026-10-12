// 把 Terraria PC 的字体 XNB（LZX 压缩的 SpriteFont）拆开：
//   纹理 -> {名字}_tex.bin（原始像素，交给 python 转 PNG）
//   字形 -> {名字}_meta.json（字符、矩形、偏移、行高……）
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Microsoft.Xna.Framework.Content;

static class Program
{
    static byte[] _buf;
    static int _pos;

    static int Main(string[] args)
    {
        if (args.Length < 2)
        {
            Console.Error.WriteLine("用法: XnbDump <font.xnb> <输出目录>");
            return 1;
        }
        string inPath = args[0];
        string outDir = args[1];
        Directory.CreateDirectory(outDir);
        string stem = Path.GetFileNameWithoutExtension(inPath);

        byte[] raw = File.ReadAllBytes(inPath);
        if (raw[0] != (byte)'X' || raw[1] != (byte)'N' || raw[2] != (byte)'B')
        {
            Console.Error.WriteLine("不是 XNB 文件");
            return 1;
        }
        byte platform = raw[3], version = raw[4], flags = raw[5];
        uint totalSize = BitConverter.ToUInt32(raw, 6);
        Console.WriteLine($"{stem}: platform={(char)platform} version={version} flags=0x{flags:X2} size={totalSize}");

        if (args.Length > 2 && args[2] == "probe")
        {
            return Probe(raw, totalSize);
        }

        if ((flags & 0x80) != 0)
        {
            uint decompressedSize = BitConverter.ToUInt32(raw, 10);
            int compLen = (int)(totalSize - 14);
            Console.WriteLine($"  LZX 压缩：解压后 {decompressedSize} 字节，压缩数据 {compLen} 字节");
            _buf = DecompressLzx(raw, 14, compLen, (int)decompressedSize);
        }
        else
        {
            _buf = raw.Skip(10).ToArray();
        }
        _pos = 0;

        if (Environment.GetEnvironmentVariable("XNB_RAW") == "1")
        {
            File.WriteAllBytes(Path.Combine(outDir, stem + "_raw.bin"), _buf);
            Console.WriteLine($"  原始解压内容已写出: {stem}_raw.bin（{_buf.Length} 字节）");
        }

        // ---- XNB 内容头 ----
        int readerCount = Read7BitInt();
        var readers = new List<string>();
        var readerVer = new List<int>();
        for (int i = 0; i < readerCount; i++)
        {
            readers.Add(ReadString());
            readerVer.Add(ReadInt32());      // FNA 风格：类型名后面跟 int32 版本号
        }
        int sharedCount = Read7BitInt();
        Console.WriteLine($"  readers({readerCount}): {string.Join(" | ", readers)}");
        Console.WriteLine($"  sharedResourceCount={sharedCount}  当前位置={_pos}");
        if (Environment.GetEnvironmentVariable("XNB_VERBOSE") == "1")
        {
            Console.WriteLine($"  对象区开头 24 字节: {BitConverter.ToString(_buf, _pos, 24)}");
        }

        // ---- SpriteFont ----
        int surfaceFormat = ReadInt32();
        int texW = ReadInt32(), texH = ReadInt32(), mipCount = ReadInt32();
        uint dataSize = ReadUInt32();
        byte[] tex = ReadBytes((int)dataSize);
        Console.WriteLine($"  纹理: format={surfaceFormat} {texW}x{texH} mip={mipCount} 数据 {dataSize} 字节");

        int glyphCount = ReadInt32();
        var glyphs = new List<int[]>();
        for (int i = 0; i < glyphCount; i++)
            glyphs.Add(new[] { ReadInt32(), ReadInt32(), ReadInt32(), ReadInt32() });

        int cropCount = ReadInt32();
        var cropping = new List<int[]>();
        for (int i = 0; i < cropCount; i++)
            cropping.Add(new[] { ReadInt32(), ReadInt32(), ReadInt32(), ReadInt32() });

        int charCount = ReadInt32();
        var chars = new List<int>();
        for (int i = 0; i < charCount; i++) chars.Add(ReadUInt16());

        float lineSpacing = ReadSingle();
        float spacing = ReadSingle();

        int kerningCount = ReadInt32();
        var kerning = new List<float[]>();
        for (int i = 0; i < kerningCount; i++)
            kerning.Add(new[] { ReadSingle(), ReadSingle(), ReadSingle() });

        bool hasDefault = ReadBoolean();
        int defaultChar = hasDefault ? ReadUInt16() : 0;

        Console.WriteLine($"  字形 {glyphCount}  裁剪 {cropCount}  字符 {charCount}  " +
                          $"lineSpacing={lineSpacing} spacing={spacing}  字距 {kerningCount}");
        Console.WriteLine($"  defaultChar={(hasDefault ? ((char)defaultChar).ToString() : "(无)")}  " +
                          $"剩余字节 {_buf.Length - _pos}");

        File.WriteAllBytes(Path.Combine(outDir, stem + "_tex.bin"), tex);

        var sb = new StringBuilder();
        sb.Append("{\n");
        sb.Append($"  \"file\": \"{stem}\",\n");
        sb.Append($"  \"surfaceFormat\": {surfaceFormat},\n");
        sb.Append($"  \"texWidth\": {texW},\n  \"texHeight\": {texH},\n");
        sb.Append($"  \"lineSpacing\": {lineSpacing.ToString(CultureInfo.InvariantCulture)},\n");
        sb.Append($"  \"spacing\": {spacing.ToString(CultureInfo.InvariantCulture)},\n");
        sb.Append($"  \"defaultChar\": {defaultChar},\n");
        sb.Append("  \"glyphs\": [\n");
        for (int i = 0; i < glyphCount; i++)
        {
            int cp = i < chars.Count ? chars[i] : 0;
            float[] k = i < kerning.Count ? kerning[i] : new float[3];
            int[] g = glyphs[i];
            int[] c = i < cropping.Count ? cropping[i] : new int[4];
            sb.Append($"    {{\"code\":{cp},\"char\":\"{Esc(cp)}\",\"x\":{g[0]},\"y\":{g[1]}," +
                      $"\"w\":{g[2]},\"h\":{g[3]},\"cx\":{c[0]},\"cy\":{c[1]},\"cw\":{c[2]},\"ch\":{c[3]}," +
                      $"\"xoff\":{F(k[0])},\"yoff\":{F(k[1])},\"xadv\":{F(k[2])}}}");
            if (i < glyphCount - 1) sb.Append(',');
            sb.Append('\n');
        }
        sb.Append("  ]\n}\n");
        File.WriteAllText(Path.Combine(outDir, stem + "_meta.json"), sb.ToString(), Encoding.UTF8);
        Console.WriteLine($"  已写出 {stem}_tex.bin / {stem}_meta.json");
        return 0;
    }

    // 探针：换窗口位数解一帧，看能不能解出 "Microsoft.Xna.Framework.Content" 这段明文
    static int Probe(byte[] raw, uint totalSize)
    {
        uint decompressedSize = BitConverter.ToUInt32(raw, 10);
        int compLen = (int)(totalSize - 14);
        Console.WriteLine($"  声明解压后 {decompressedSize} 字节 / 压缩 {compLen} 字节");
        Console.WriteLine($"  压缩流前 16 字节: {BitConverter.ToString(raw, 14, 16)}");
        for (int bits = 15; bits <= 21; bits++)
        {
            try
            {
                var dec = new LzxDecoder(bits);
                using var inStream = new MemoryStream(raw, 14, compLen, false);
                var outBuf = new byte[Math.Min(1 << 20, (int)decompressedSize)];
                int hi = inStream.ReadByte(), lo = inStream.ReadByte();
                int blockSize = (hi << 8) | lo;
                int frameSize = 0x8000;
                if (hi == 0xFF)
                {
                    hi = lo; lo = inStream.ReadByte();
                    frameSize = (hi << 8) | lo;
                    hi = inStream.ReadByte(); lo = inStream.ReadByte();
                    blockSize = (hi << 8) | lo;
                }
                if (frameSize > outBuf.Length) frameSize = outBuf.Length;
                Console.Write($"  bits={bits}: block={blockSize} frame={frameSize} -> ");
                using (var outStream = new MemoryStream(outBuf, 0, frameSize, true))
                {
                    dec.Decompress(inStream, blockSize, outStream, frameSize);
                }
                string head = Encoding.ASCII.GetString(outBuf, 0, 64);
                bool ascii = head.Contains("Microsoft") || head.Contains("Xna");
                Console.WriteLine($"OK  前 64 字节: {new string(head.Select(c => c < 32 || c > 126 ? '.' : c).ToArray())}" +
                                  (ascii ? "   ★ 命中 XNA 明文" : ""));
            }
            catch (Exception exc)
            {
                Console.WriteLine($"失败 {exc.GetType().Name}: {exc.Message}");
            }
        }
        return 0;
    }

    static string F(float f) => f.ToString("0.####", CultureInfo.InvariantCulture);

    static string Esc(int code)
    {
        if (code == 0) return "";
        if (code == 34) return "\\\"";
        if (code == 92) return "\\\\";
        if (code < 32) return "";
        return ((char)code).ToString();
    }

    // ---------- LZX ----------
    static byte[] DecompressLzx(byte[] src, int offset, int compressedLen, int decompressedLen)
    {
        var dec = new LzxDecoder(16);
        var outBuf = new byte[decompressedLen];
        using var inStream = new MemoryStream(src, offset, compressedLen, false);
        int decoded = 0;
        int frameNo = 0;
        bool verbose = Environment.GetEnvironmentVariable("XNB_VERBOSE") == "1";
        while (decoded < decompressedLen && inStream.Position + 2 <= compressedLen)
        {
            int hi = inStream.ReadByte(), lo = inStream.ReadByte();
            if (hi < 0 || lo < 0) break;
            int blockSize = (hi << 8) | lo;
            int frameSize = 0x8000;
            if (hi == 0xFF)
            {
                hi = lo; lo = inStream.ReadByte();
                frameSize = (hi << 8) | lo;
                hi = inStream.ReadByte(); lo = inStream.ReadByte();
                if (hi < 0 || lo < 0) break;
                blockSize = (hi << 8) | lo;
            }
            else if (frameSize > decompressedLen - decoded)
            {
                frameSize = decompressedLen - decoded;
            }
            if (blockSize == 0 || frameSize == 0) break;
            long before = inStream.Position;
            try
            {
                using var outStream = new MemoryStream(outBuf, decoded, frameSize, true);
                dec.Decompress(inStream, blockSize, outStream, frameSize);
            }
            catch (Exception exc)
            {
                Console.WriteLine($"  ★ 第 {frameNo} 帧失败（out={decoded} block={blockSize} " +
                                  $"frame={frameSize} 流位置={before}）: {exc.GetType().Name} {exc.Message}");
                break;
            }
            if (verbose && (frameNo < 3 || frameNo % 200 == 0))
                Console.WriteLine($"    帧 {frameNo}: block={blockSize} frame={frameSize} " +
                                  $"用了 {inStream.Position - before} 字节  out={decoded}");
            // 位缓冲按 16 位成对读，会把流多推 2 字节；每帧解完对齐回 blockSize 处
            inStream.Position = before + blockSize;
            decoded += frameSize;
            frameNo++;
        }
        Console.WriteLine($"  解压完成：{decoded} / {decompressedLen} 字节（{frameNo} 帧）");
        return outBuf;
    }

    // ---------- 读原语 ----------
    static int Read7BitInt()
    {
        int result = 0, shift = 0;
        while (true)
        {
            byte b = _buf[_pos++];
            result |= (b & 0x7F) << shift;
            if ((b & 0x80) == 0) break;
            shift += 7;
        }
        return result;
    }

    static string ReadString()
    {
        int len = Read7BitInt();
        string s = Encoding.UTF8.GetString(_buf, _pos, len);
        _pos += len;
        return s;
    }

    static int ReadInt32() { int v = BitConverter.ToInt32(_buf, _pos); _pos += 4; return v; }
    static uint ReadUInt32() { uint v = BitConverter.ToUInt32(_buf, _pos); _pos += 4; return v; }
    static ushort ReadUInt16() { ushort v = BitConverter.ToUInt16(_buf, _pos); _pos += 2; return v; }
    static float ReadSingle() { float v = BitConverter.ToSingle(_buf, _pos); _pos += 4; return v; }
    static bool ReadBoolean() { bool v = _buf[_pos] != 0; _pos += 1; return v; }
    static byte[] ReadBytes(int n) { var v = _buf.Skip(_pos).Take(n).ToArray(); _pos += n; return v; }
}
