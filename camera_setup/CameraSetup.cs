using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using Microsoft.Win32;

[ComImport, Guid("B79BB0B0-33C1-11D1-ABE1-00A0C905F375"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IFilterMapper2
{
    [PreserveSig] int CreateCategory(ref Guid category, int merit, [MarshalAs(UnmanagedType.LPWStr)] string name);
    [PreserveSig] int UnregisterFilter(ref Guid category, [MarshalAs(UnmanagedType.LPWStr)] string instance, ref Guid filter);
    [PreserveSig] int RegisterFilter(ref Guid filter, [MarshalAs(UnmanagedType.LPWStr)] string name,
        IntPtr moniker, ref Guid category, [MarshalAs(UnmanagedType.LPWStr)] string instance, ref RegFilter2 info);
}

[StructLayout(LayoutKind.Sequential)]
struct RegFilter2 { public uint version, merit, count; public IntPtr pins; }
[StructLayout(LayoutKind.Sequential)]
struct RegPin {
    public IntPtr name;
    public int rendered, output, zero, many;
    public IntPtr connectsFilter, connectsPin;
    public uint count;
    public IntPtr types;
}
[StructLayout(LayoutKind.Sequential)]
struct RegType { public IntPtr major, minor; }

class CameraSetup
{
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr LoadLibrary(string path);
    [DllImport("kernel32", CharSet = CharSet.Ansi, SetLastError = true)]
    static extern IntPtr GetProcAddress(IntPtr module, string name);
    [DllImport("kernel32")]
    static extern bool FreeLibrary(IntPtr module);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int GetClassObject(ref Guid clsid, ref Guid iid, out IntPtr result);

    static readonly string Name = "MyVTuber Camera";
    static Guid Filter = new Guid(Environment.Is64BitProcess
        ? "5C2CD55C-92AD-4999-8666-912BD3E70012"
        : "5C2CD55C-92AD-4999-8666-912BD3E70022");
    static Guid Category = new Guid("860BB310-5D01-11D0-BD3B-00A0C911CE86");
    static Guid Mapper = new Guid("CDA42200-BD88-11D0-BD4E-00A0C911CE86");
    static string ClassKey { get { return @"SOFTWARE\Classes\CLSID\" + Filter.ToString("B"); } }
    static string InstanceKey { get { return @"SOFTWARE\Classes\CLSID\" + Category.ToString("B") + @"\Instance\" + Filter.ToString("B"); } }
    static string Dll { get { return Path.Combine(AppDomain.CurrentDomain.BaseDirectory,
        Environment.Is64BitProcess ? "UnityCaptureFilter64.dll" : "UnityCaptureFilter32.dll"); } }

    static IFilterMapper2 GetMapper() {
        return (IFilterMapper2)Activator.CreateInstance(Type.GetTypeFromCLSID(Mapper, true));
    }
    static void Check(int hr) { if (hr < 0) Marshal.ThrowExceptionForHR(hr); }
    static bool Exists(string key) {
        using (RegistryKey k = Registry.LocalMachine.OpenSubKey(key)) return k != null;
    }
    static bool Owned() {
        using (RegistryKey k = Registry.LocalMachine.OpenSubKey(ClassKey))
        using (RegistryKey server = Registry.LocalMachine.OpenSubKey(ClassKey + @"\InprocServer32"))
        using (RegistryKey instance = Registry.LocalMachine.OpenSubKey(InstanceKey))
        {
            if (k == null || server == null || instance == null) return false;
            object name = k.GetValue("");
            object serverPath = server.GetValue("");
            object devicePath = instance.GetValue("DevicePath");
            return name is string && (string)name == Name &&
                serverPath is string && String.Equals((string)serverPath, Dll,
                    StringComparison.OrdinalIgnoreCase) &&
                devicePath is string && String.Equals((string)devicePath, "foo:bar",
                    StringComparison.OrdinalIgnoreCase);
        }
    }
    static bool ReferencesDll() {
        using (RegistryKey server = Registry.LocalMachine.OpenSubKey(ClassKey + @"\InprocServer32"))
        {
            object serverPath = server == null ? null : server.GetValue("");
            return serverPath is string && String.Equals((string)serverPath, Dll,
                StringComparison.OrdinalIgnoreCase);
        }
    }
    static IntPtr Alloc<T>(T value) {
        IntPtr p = Marshal.AllocCoTaskMem(Marshal.SizeOf(typeof(T)));
        Marshal.StructureToPtr(value, p, false);
        return p;
    }
    static void Install() {
        if (!File.Exists(Dll)) throw new Exception("Camera DLL missing: " + Dll);
        if (Exists(ClassKey) || Exists(InstanceKey)) throw new Exception("Camera slot is already occupied. Nothing was changed.");
        bool created = false, registered = false;
        IFilterMapper2 mapper = null;
        IntPtr major = IntPtr.Zero, minor = IntPtr.Zero, types = IntPtr.Zero, pin = IntPtr.Zero, name = IntPtr.Zero;
        try {
            mapper = GetMapper();
            using (RegistryKey k = Registry.LocalMachine.CreateSubKey(ClassKey)) {
                created = true;
                k.SetValue("", Name);
                using (RegistryKey server = k.CreateSubKey("InprocServer32")) {
                    server.SetValue("", Dll);
                    server.SetValue("ThreadingModel", "Both");
                }
            }
            major = Alloc(new Guid("73646976-0000-0010-8000-00AA00389B71"));
            minor = Alloc(Guid.Empty);
            types = Alloc(new RegType { major = major, minor = minor });
            name = Marshal.StringToCoTaskMemUni("Output");
            pin = Alloc(new RegPin { name = name, output = 1, count = 1, types = types });
            RegFilter2 info = new RegFilter2 { version = 1, merit = 0x200000, count = 1, pins = pin };
            Check(mapper.RegisterFilter(ref Filter, Name, IntPtr.Zero, ref Category, null, ref info));
            registered = true;
            using (RegistryKey k = Registry.LocalMachine.OpenSubKey(InstanceKey, true)) {
                if (k == null) throw new Exception("Camera category registration was not created.");
                k.SetValue("DevicePath", "foo:bar");
            }
        } catch {
            if (registered && mapper != null) { try { mapper.UnregisterFilter(ref Category, null, ref Filter); } catch {} }
            if (created) { try { Registry.LocalMachine.DeleteSubKeyTree(ClassKey, false); } catch {} }
            throw;
        } finally {
            foreach (IntPtr p in new IntPtr[] { pin, types, major, minor, name })
                if (p != IntPtr.Zero) Marshal.FreeCoTaskMem(p);
            if (mapper != null) Marshal.ReleaseComObject(mapper);
        }
    }
    static void Remove() {
        if (!Owned()) throw new Exception("This camera slot does not belong to this folder. Nothing was removed.");
        IFilterMapper2 mapper = GetMapper();
        try { Check(mapper.UnregisterFilter(ref Category, null, ref Filter)); }
        finally { Marshal.ReleaseComObject(mapper); }
        Registry.LocalMachine.DeleteSubKeyTree(ClassKey, false);
    }
    static void Probe() {
        IntPtr module = LoadLibrary(Dll);
        if (module == IntPtr.Zero) throw new Exception("Cannot load camera DLL.");
        try {
            IntPtr entry = GetProcAddress(module, "DllGetClassObject");
            if (entry == IntPtr.Zero) throw new Exception("Camera factory export is missing.");
            GetClassObject factory = (GetClassObject)Marshal.GetDelegateForFunctionPointer(entry, typeof(GetClassObject));
            Guid iid = new Guid("00000001-0000-0000-C000-000000000046");
            IntPtr result;
            Check(factory(ref Filter, ref iid, out result));
            if (result != IntPtr.Zero) Marshal.Release(result);
            IFilterMapper2 mapper = GetMapper();
            Marshal.ReleaseComObject(mapper);
        } finally { FreeLibrary(module); }
        Console.WriteLine("Camera factory and DirectShow mapper available.");
    }
    static int Main(string[] args) {
        try {
            string action = args.Length == 0 ? "check" : args[0].ToLowerInvariant();
            if (action == "check") {
                bool classExists = Exists(ClassKey), instanceExists = Exists(InstanceKey);
                Console.WriteLine(!classExists && !instanceExists ? "available" :
                    Owned() ? "installed" : ReferencesDll() ? "conflict" : "occupied");
                return 0;
            }
            if (action == "probe") { Probe(); return 0; }
            if (action != "install" && action != "remove") throw new Exception("Unknown action.");
            using (WindowsIdentity identity = WindowsIdentity.GetCurrent()) {
                if (!new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator))
                    throw new Exception("Run the setup as administrator.");
            }
            if (action == "install") Install(); else Remove();
            Console.WriteLine(Name + " " + action + " completed.");
            return 0;
        } catch (Exception e) {
            Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}

