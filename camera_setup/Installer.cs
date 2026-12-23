using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

class Installer
{
    static readonly string[] Files = {
        "UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll",
        "CameraSetup-x64.exe", "CameraSetup-x86.exe", "MyVTuber.exe", "MyVTuber_Uninstall.exe"
    };
    const string Entry = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\MyVTuberStudio";
    static string Legacy {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "MyVTuber Camera"); }
    }
    static string DefaultFolder {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "MyVTuber Studio"); }
    }
    static string Shortcut {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), "MyVTuber.lnk"); }
    }
    static string Normalize(string path) {
        if (String.IsNullOrWhiteSpace(path) || !Path.IsPathRooted(path))
            throw new Exception("Укажите полный путь к папке.");
        string full = Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        string root = Path.GetPathRoot(full);
        if (String.IsNullOrEmpty(root) || full.Length <= root.TrimEnd('\\', '/').Length ||
            full.StartsWith(@"\\"))
            throw new Exception("Выберите отдельную папку на локальном диске.");
        return full;
    }
    static string InstalledFolder() {
        using (RegistryKey key = Registry.LocalMachine.OpenSubKey(Entry)) {
            if (key != null) return Normalize((string)key.GetValue("InstallLocation"));
        }
        if (File.Exists(Path.Combine(Legacy, "MyVTuber.exe")) &&
            File.Exists(Path.Combine(Legacy, "CameraSetup-x64.exe")) &&
            File.Exists(Path.Combine(Legacy, "CameraSetup-x86.exe"))) return Legacy;
        return null;
    }
    static void Register(string folder) {
        using (RegistryKey key = Registry.LocalMachine.CreateSubKey(Entry)) {
            key.SetValue("DisplayName", "MyVTuber Studio");
            key.SetValue("DisplayVersion", BuildInfo.Version);
            key.SetValue("InstallLocation", folder);
            key.SetValue("UninstallString", "\"" + Path.Combine(folder, "MyVTuber_Uninstall.exe") + "\"");
            key.SetValue("DisplayIcon", Path.Combine(folder, "MyVTuber.exe"));
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }
    static string ShortcutTarget() {
        if (!File.Exists(Shortcut)) return null;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Shortcut);
        return (string)link.TargetPath;
    }
    static void CreateShortcut(string folder) {
        if (File.Exists(Shortcut)) return;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Shortcut);
        link.TargetPath = Path.Combine(folder, "MyVTuber.exe");
        link.WorkingDirectory = folder;
        link.Save();
    }
    static string Run(string folder, string arch, string action) {
        var info = new ProcessStartInfo(Path.Combine(folder, "CameraSetup-" + arch + ".exe"), action);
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
    static void Install(string folder) {
        if (!Environment.Is64BitOperatingSystem) throw new Exception("Windows x64 is required.");
        if (Directory.Exists(folder) && Directory.GetFileSystemEntries(folder).Length != 0)
            throw new Exception("Папка должна быть пустой.");
        Directory.CreateDirectory(folder);
        bool installed64 = false, installed86 = false;
        try {
            foreach (string file in Files) {
                using (Stream input = Assembly.GetExecutingAssembly().GetManifestResourceStream(file)) {
                    if (input == null) throw new Exception("Missing embedded file: " + file);
                    using (Stream output = new FileStream(Path.Combine(folder, file), FileMode.CreateNew))
                        input.CopyTo(output);
                }
            }
            Run(folder, "x64", "probe");
            Run(folder, "x86", "probe");
            if (Run(folder, "x64", "check") != "available" || Run(folder, "x86", "check") != "available")
                throw new Exception("Слот виртуальной камеры уже занят.");
            Run(folder, "x64", "install");
            installed64 = true;
            Run(folder, "x86", "install");
            installed86 = true;
            Register(folder);
        } catch {
            bool removed = true;
            if (installed86) { try { Run(folder, "x86", "remove"); } catch { removed = false; } }
            if (installed64) { try { Run(folder, "x64", "remove"); } catch { removed = false; } }
            if (removed) {
                foreach (string file in Files) {
                    string path = Path.Combine(folder, file);
                    if (File.Exists(path)) File.Delete(path);
                }
                if (Directory.GetFileSystemEntries(folder).Length == 0) Directory.Delete(folder);
            }
            throw;
        }
        try { CreateShortcut(folder); } catch {}
    }
    static void Remove(string folder, bool legacy) {
        string registered = InstalledFolder();
        if (registered == null || !String.Equals(registered, folder, StringComparison.OrdinalIgnoreCase))
            throw new Exception("Путь установки не совпадает.");
        if (Run(folder, "x64", "check") != "installed" || Run(folder, "x86", "check") != "installed")
            throw new Exception("Зарегистрированная камера не соответствует этой установке.");
        string app = Path.Combine(folder, "MyVTuber.exe");
        using (File.Open(app, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) {}
        Run(folder, "x86", "remove");
        Run(folder, "x64", "remove");
        try {
            if (String.Equals(ShortcutTarget(), app, StringComparison.OrdinalIgnoreCase)) File.Delete(Shortcut);
        } catch {}
        if (!legacy) Registry.LocalMachine.DeleteSubKeyTree(Entry, false);
        foreach (string file in Files) {
            string path = Path.Combine(folder, file);
            if (File.Exists(path)) File.Delete(path);
        }
        if (Directory.GetFileSystemEntries(folder).Length == 0) Directory.Delete(folder);
    }
    static string ChooseFolder(string initial) {
        using (Form form = new Form()) {
            form.Text = "Установка MyVTuber Studio";
            form.Width = 580; form.Height = 190;
            form.StartPosition = FormStartPosition.CenterScreen;
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.MaximizeBox = false; form.MinimizeBox = false;
            Label label = new Label { Left = 16, Top = 16, Width = 530, Text = "Папка установки, например D:\\MyVTuber Studio" };
            TextBox path = new TextBox { Left = 16, Top = 42, Width = 430, Text = initial };
            Button browse = new Button { Left = 454, Top = 40, Width = 95, Text = "Обзор…" };
            Button install = new Button { Left = 350, Top = 90, Width = 95, Text = "Установить" };
            Button cancel = new Button { Left = 454, Top = 90, Width = 95, Text = "Отмена", DialogResult = DialogResult.Cancel };
            browse.Click += delegate {
                using (FolderBrowserDialog dialog = new FolderBrowserDialog()) {
                    dialog.Description = "Выберите папку установки";
                    if (Directory.Exists(path.Text)) dialog.SelectedPath = path.Text;
                    if (dialog.ShowDialog(form) == DialogResult.OK) path.Text = dialog.SelectedPath;
                }
            };
            string selected = null;
            install.Click += delegate {
                try { selected = Normalize(path.Text); form.DialogResult = DialogResult.OK; }
                catch (Exception e) { MessageBox.Show(form, e.Message, form.Text); }
            };
            form.Controls.AddRange(new Control[] { label, path, browse, install, cancel });
            form.AcceptButton = install; form.CancelButton = cancel;
            return form.ShowDialog() == DialogResult.OK ? selected : null;
        }
    }
#if UNINSTALLER
    static void LaunchRemoval() {
        string folder = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        string temp = Path.Combine(Path.GetTempPath(), "MyVTuber-uninstall-" + Guid.NewGuid().ToString("N") + ".exe");
        File.Copy(Assembly.GetExecutingAssembly().Location, temp);
        Process.Start(new ProcessStartInfo(temp, "--remove \"" + folder + "\" " + Process.GetCurrentProcess().Id) {
            UseShellExecute = false
        });
    }
#endif
    [STAThread]
    static void Main(string[] args) {
        Application.EnableVisualStyles();
        try {
#if UNINSTALLER
            if (args.Length == 3 && args[0] == "--remove") {
                try { using (Process parent = Process.GetProcessById(Int32.Parse(args[2]))) parent.WaitForExit(); }
                catch (ArgumentException) {}
                string folder = Normalize(args[1]);
                if (MessageBox.Show("Удалить MyVTuber Studio и виртуальную камеру?", "MyVTuber Studio",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
                Remove(folder, false);
                MessageBox.Show("MyVTuber Studio удалён.", "MyVTuber Studio");
            } else LaunchRemoval();
#else
            string previous = InstalledFolder();
            string folder = ChooseFolder(previous ?? DefaultFolder);
            if (folder == null) return;
            if (Directory.Exists(folder) && Directory.GetFileSystemEntries(folder).Length != 0 &&
                !String.Equals(folder, previous, StringComparison.OrdinalIgnoreCase))
                throw new Exception("Выберите пустую папку.");
            if (previous != null) {
                if (MessageBox.Show("Предыдущая версия будет удалена перед установкой. Продолжить?", "MyVTuber Studio",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
                Remove(previous, String.Equals(previous, Legacy, StringComparison.OrdinalIgnoreCase) &&
                    !File.Exists(Path.Combine(previous, "MyVTuber_Uninstall.exe")));
            }
            Install(folder);
            MessageBox.Show("MyVTuber Studio установлен в " + folder, "MyVTuber Studio");
#endif
        } catch (Exception e) {
            MessageBox.Show("Операция не завершена. Закрой MyVTuber и приложения камеры.\n\n" + e.Message,
                "MyVTuber Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
