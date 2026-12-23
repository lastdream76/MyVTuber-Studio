using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

class Installer
{
    static readonly string[] Files = { "UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll",
                                       "CameraSetup-x64.exe", "CameraSetup-x86.exe", "MyVTuber.exe" };
    static string Folder {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "MyVTuber Camera"); }
    }
    static string Shortcut {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), "MyVTuber.lnk"); }
    }
    static void CreateShortcut() {
        if (File.Exists(Shortcut)) return;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Shortcut);
        link.TargetPath = Path.Combine(Folder, "MyVTuber.exe");
        link.WorkingDirectory = Folder;
        link.Save();
    }
    static void RemoveShortcut() {
        if (!File.Exists(Shortcut)) return;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Shortcut);
        string target = link.TargetPath;
        if (String.Equals(target, Path.Combine(Folder, "MyVTuber.exe"), StringComparison.OrdinalIgnoreCase))
            File.Delete(Shortcut);
    }
    static string Run(string arch, string action) {
        var info = new ProcessStartInfo(Path.Combine(Folder, "CameraSetup-" + arch + ".exe"), action);
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        info.RedirectStandardOutput = true;
        info.RedirectStandardError = true;
        using (Process p = Process.Start(info)) {
            string output = p.StandardOutput.ReadToEnd();
            string error = p.StandardError.ReadToEnd();
            p.WaitForExit();
            if (p.ExitCode != 0) throw new Exception(error.Length > 0 ? error : "Camera setup failed.");
            return output.Trim();
        }
    }
    static void Install() {
        if (!Environment.Is64BitOperatingSystem) throw new Exception("Windows x64 is required.");
        if (Directory.Exists(Folder)) throw new Exception("The camera folder already exists. Remove the previous installation first.");
        Directory.CreateDirectory(Folder);
        bool installed64 = false;
        try {
            foreach (string file in Files) {
                using (Stream input = Assembly.GetExecutingAssembly().GetManifestResourceStream(file)) {
                    if (input == null) throw new Exception("Missing embedded file: " + file);
                    using (Stream output = new FileStream(Path.Combine(Folder, file), FileMode.CreateNew)) input.CopyTo(output);
                }
            }
            Run("x64", "probe");
            Run("x86", "probe");
            if (Run("x64", "check") != "available" || Run("x86", "check") != "available")
                throw new Exception("The second camera slot is occupied. Existing cameras were left unchanged.");
            Run("x64", "install");
            installed64 = true;
            Run("x86", "install");
        } catch {
            if (installed64) {
                try { Run("x64", "remove"); installed64 = false; } catch {}
            }
            if (!installed64) {
                foreach (string file in Files) {
                    string path = Path.Combine(Folder, file);
                    if (File.Exists(path)) File.Delete(path);
                }
                if (Directory.GetFileSystemEntries(Folder).Length == 0) Directory.Delete(Folder);
            }
            throw;
        }
    }
    static void Remove() {
        if (Run("x64", "check") != "installed" || Run("x86", "check") != "installed")
            throw new Exception("The registered camera does not match this installation.");
        string app = Path.Combine(Folder, "MyVTuber.exe");
        if (File.Exists(app)) { using (File.Open(app, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) {} }
        Run("x86", "remove");
        Run("x64", "remove");
        try { RemoveShortcut(); } catch {}
        foreach (string file in Files) File.Delete(Path.Combine(Folder, file));
        if (Directory.GetFileSystemEntries(Folder).Length == 0) Directory.Delete(Folder);
    }
    [STAThread]
    static void Main(string[] args) {
        try {
            if ((args.Length > 0 && args[0] == "--uninstall") || Directory.Exists(Folder)) {
                if (MessageBox.Show("Удалить установленный MyVTuber и виртуальную камеру?", "MyVTuber",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
                Remove();
                MessageBox.Show("MyVTuber удалён.", "MyVTuber");
            } else {
                if (MessageBox.Show("Установить MyVTuber и виртуальную камеру? Камера VTube Studio сохранится.",
                    "Установка MyVTuber", MessageBoxButtons.OKCancel) != DialogResult.OK) return;
                Install();
                string shortcutMessage = "";
                try { CreateShortcut(); } catch { shortcutMessage = "\nПриложение находится в " + Folder; }
                MessageBox.Show("Готово! Открой MyVTuber с рабочего стола, затем Camera → Start virtual camera." +
                    "\nВ Discord выбери MyVTuber Camera." + shortcutMessage, "MyVTuber");
            }
        } catch (Exception e) {
            MessageBox.Show("Установка или удаление не завершены. Закрой MyVTuber и приложения камеры.\n\n" + e.Message,
                "Ошибка MyVTuber", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}

