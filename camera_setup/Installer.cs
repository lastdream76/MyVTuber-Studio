using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Win32;

static class Installer
{
    static readonly string[] Files = {
        "UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll",
        "CameraSetup-x64.exe", "CameraSetup-x86.exe", "MyVTuber.exe", "MyVTuber_Uninstall.exe"
    };
    const string Entry = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\MyVTuberStudio";
    const string SettingsFolder = "MyVTuber";
    const string SettingsFile = "settings.json";

    static string DefaultFolder
    {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            "MyVTuber Studio"); }
    }

    static string DesktopShortcut
    {
        get { return Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.CommonDesktopDirectory), "MyVTuber Studio.lnk"); }
    }

    static string StartMenuFolder
    {
        get { return Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.CommonPrograms), "MyVTuber Studio"); }
    }

    static string Normalize(string path)
    {
        if (String.IsNullOrWhiteSpace(path) || !Path.IsPathRooted(path))
            throw new Exception("Choose an absolute installation folder.");
        string full = Path.GetFullPath(path).TrimEnd(
            Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        string root = Path.GetPathRoot(full);
        if (String.IsNullOrEmpty(root) || full.Length <= root.TrimEnd('\\', '/').Length ||
            full.StartsWith(@"\\"))
            throw new Exception("Choose a dedicated folder on a local drive, not a drive root or network share.");

        for (DirectoryInfo current = new DirectoryInfo(full); current != null; current = current.Parent)
        {
            if (current.Exists && (current.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new Exception("Installation folders cannot be inside a junction or symbolic link.");
        }
        return full;
    }

    static bool IsAmd64Windows()
    {
        SYSTEM_INFO info;
        GetNativeSystemInfo(out info);
        return info.processorArchitecture == 9;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct SYSTEM_INFO
    {
        public ushort processorArchitecture;
        public ushort reserved;
        public uint pageSize;
        public IntPtr minimumApplicationAddress;
        public IntPtr maximumApplicationAddress;
        public UIntPtr activeProcessorMask;
        public uint numberOfProcessors;
        public uint processorType;
        public uint allocationGranularity;
        public ushort processorLevel;
        public ushort processorRevision;
    }

    [DllImport("kernel32.dll")]
    static extern void GetNativeSystemInfo(out SYSTEM_INFO info);

    static string InstalledFolder()
    {
        using (RegistryKey key = Registry.LocalMachine.OpenSubKey(Entry))
        {
            if (key != null)
            {
                object value = key.GetValue("InstallLocation");
                if (!(value is string) || String.IsNullOrWhiteSpace((string)value))
                    throw new Exception("The existing installation registration is incomplete.");
                return Normalize((string)value);
            }
        }
        return null;
    }

    static void Register(string folder)
    {
        using (RegistryKey key = Registry.LocalMachine.CreateSubKey(Entry))
        {
            key.SetValue("DisplayName", "MyVTuber Studio");
            key.SetValue("DisplayVersion", BuildInfo.Version);
            key.SetValue("Publisher", "lastdream76");
            key.SetValue("InstallLocation", folder);
            key.SetValue("UninstallString",
                "\"" + Path.Combine(folder, "MyVTuber_Uninstall.exe") + "\"");
            key.SetValue("DisplayIcon", Path.Combine(folder, "MyVTuber.exe"));
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }

    static string ShortcutTarget(string path)
    {
        if (!File.Exists(path)) return null;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(path);
        return (string)link.TargetPath;
    }

    static bool CreateShortcut(string path, string target, string workingDirectory)
    {
        if (File.Exists(path))
        {
            if (String.Equals(ShortcutTarget(path), target, StringComparison.OrdinalIgnoreCase))
                return false;
            throw new Exception("A different shortcut already exists: " + path);
        }
        string parent = Path.GetDirectoryName(path);
        if (!Directory.Exists(parent)) Directory.CreateDirectory(parent);
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(path);
        link.TargetPath = target;
        link.WorkingDirectory = workingDirectory;
        link.Save();
        if (!File.Exists(path)) throw new Exception("Windows did not create the shortcut: " + path);
        return true;
    }

    static void DeleteOwnedShortcut(string path, string target, IList<string> warnings)
    {
        if (!File.Exists(path)) return;
        try
        {
            if (String.Equals(ShortcutTarget(path), target, StringComparison.OrdinalIgnoreCase))
                File.Delete(path);
        }
        catch (Exception e)
        {
            warnings.Add("Could not remove shortcut " + path + ": " + e.Message);
        }
    }

    static string Run(string folder, string arch, string action)
    {
        string helper = Path.Combine(folder, "CameraSetup-" + arch + ".exe");
        if (!File.Exists(helper))
            throw new Exception("Camera setup helper is missing: " + helper);
        ProcessStartInfo info = new ProcessStartInfo(helper, action);
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        info.RedirectStandardOutput = true;
        info.RedirectStandardError = true;
        using (Process process = Process.Start(info))
        {
            string output = process.StandardOutput.ReadToEnd();
            string error = process.StandardError.ReadToEnd();
            process.WaitForExit();
            if (process.ExitCode != 0)
                throw new Exception(String.IsNullOrWhiteSpace(error)
                    ? "Camera setup action failed: " + action : error.Trim());
            return output.Trim();
        }
    }

    static void Report(BackgroundWorker worker, int percent, string message)
    {
        worker.ReportProgress(percent, message);
    }

    static void Install(InstallRequest request, BackgroundWorker worker)
    {
        List<string> cameraAttempts = new List<string>();
        List<string> createdShortcuts = new List<string>();
        bool registrationAttempted = false;
        bool folderTouched = false;
        bool folderCreated = false;
        try
        {
            if (!IsAmd64Windows())
                throw new Exception("MyVTuber Studio requires Windows 10/11 x64.");
            if (InstalledFolder() != null)
                throw new Exception("An earlier version is installed. Uninstall it from Windows Settings first; your settings will be kept.");
            if (Directory.Exists(request.Folder) && Directory.GetFileSystemEntries(request.Folder).Length != 0)
                throw new Exception("Choose an empty installation folder.");

            Report(worker, 5, "Preparing the installation folder…");
            folderCreated = !Directory.Exists(request.Folder);
            Directory.CreateDirectory(request.Folder);
            folderTouched = true;
            for (int i = 0; i < Files.Length; i++)
            {
                string name = Files[i];
                Report(worker, 10 + i * 4, "Installing " + name + "…");
                using (Stream input = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
                {
                    if (input == null) throw new Exception("Installer resource is missing: " + name);
                    using (Stream output = new FileStream(
                        Path.Combine(request.Folder, name), FileMode.CreateNew, FileAccess.Write))
                        input.CopyTo(output);
                }
            }

            if (request.InstallCamera)
            {
                Report(worker, 40, "Checking the virtual camera component…");
                foreach (string arch in new string[] { "x64", "x86" })
                {
                    Run(request.Folder, arch, "probe");
                    string state = Run(request.Folder, arch, "check");
                    if (state != "available")
                        throw new Exception("The " + arch + " virtual camera registration is not available (" +
                            state + "). Existing camera registrations were left unchanged.");
                }
                foreach (string arch in new string[] { "x64", "x86" })
                {
                    Report(worker, arch == "x64" ? 50 : 58,
                        "Registering the " + arch + " virtual camera…");
                    cameraAttempts.Add(arch);
                    Run(request.Folder, arch, "install");
                    if (Run(request.Folder, arch, "check") != "installed")
                        throw new Exception("Windows did not confirm the " + arch + " camera registration.");
                }
            }

            Report(worker, 70, "Creating selected shortcuts…");
            string app = Path.Combine(request.Folder, "MyVTuber.exe");
            if (request.DesktopShortcut)
            {
                if (CreateShortcut(DesktopShortcut, app, request.Folder))
                    createdShortcuts.Add(DesktopShortcut);
            }
            if (request.StartMenuShortcut)
            {
                string start = Path.Combine(StartMenuFolder, "MyVTuber Studio.lnk");
                string uninstall = Path.Combine(StartMenuFolder, "Uninstall MyVTuber Studio.lnk");
                if (CreateShortcut(start, app, request.Folder))
                    createdShortcuts.Add(start);
                if (CreateShortcut(uninstall,
                        Path.Combine(request.Folder, "MyVTuber_Uninstall.exe"), request.Folder))
                    createdShortcuts.Add(uninstall);
            }

            Report(worker, 85, "Registering MyVTuber Studio with Windows…");
            registrationAttempted = true;
            Register(request.Folder);
            Report(worker, 100, "Installation complete.");
        }
        catch (Exception installError)
        {
            List<string> rollbackErrors = new List<string>();
            foreach (string shortcut in createdShortcuts)
            {
                try
                {
                    string target = shortcut.EndsWith("Uninstall MyVTuber Studio.lnk",
                        StringComparison.OrdinalIgnoreCase)
                        ? Path.Combine(request.Folder, "MyVTuber_Uninstall.exe")
                        : Path.Combine(request.Folder, "MyVTuber.exe");
                    DeleteOwnedShortcut(shortcut, target, rollbackErrors);
                }
                catch (Exception e) { rollbackErrors.Add(e.Message); }
            }

            foreach (string arch in cameraAttempts.ToArray())
            {
                try
                {
                    string state = Run(request.Folder, arch, "check");
                    if (state == "installed")
                    {
                        Run(request.Folder, arch, "probe");
                        Run(request.Folder, arch, "remove");
                        if (Run(request.Folder, arch, "check") != "available")
                            throw new Exception(arch + " camera registration remains.");
                    }
                    else if (state != "available")
                    {
                        throw new Exception(arch + " camera registration ownership is unclear.");
                    }
                }
                catch (Exception e) { rollbackErrors.Add(e.Message); }
            }

            if (registrationAttempted)
            {
                try { Registry.LocalMachine.DeleteSubKeyTree(Entry, false); }
                catch (Exception e) { rollbackErrors.Add("Could not remove Windows registration: " + e.Message); }
            }
            if (rollbackErrors.Count == 0 && folderTouched)
            {
                foreach (string file in Files)
                {
                    string path = Path.Combine(request.Folder, file);
                    try
                    {
                        if (File.Exists(path)) File.Delete(path);
                    }
                    catch (Exception e) { rollbackErrors.Add("Could not remove " + path + ": " + e.Message); }
                }
                if (folderCreated && Directory.Exists(request.Folder) &&
                    Directory.GetFileSystemEntries(request.Folder).Length == 0)
                {
                    try { Directory.Delete(request.Folder); }
                    catch (Exception e) { rollbackErrors.Add("Could not remove the installation folder: " + e.Message); }
                }
                else if (Directory.Exists(request.Folder) &&
                    Directory.GetFileSystemEntries(request.Folder).Length > 0)
                {
                    rollbackErrors.Add("The installation folder contains additional files and was kept: " +
                        request.Folder);
                }
            }
            if (rollbackErrors.Count > 0)
                throw new Exception(installError.Message + Environment.NewLine +
                    "Rollback was incomplete; installation files were retained at " +
                    request.Folder + "." + Environment.NewLine +
                    String.Join(Environment.NewLine, rollbackErrors.ToArray()), installError);
            throw;
        }
    }

    static List<string> Remove(string folder, bool keepSettings)
    {
        List<string> warnings = new List<string>();
        string registered = InstalledFolder();
        if (registered == null || !String.Equals(registered, folder, StringComparison.OrdinalIgnoreCase))
            throw new Exception("The installation path does not match its Windows registration.");
        foreach (string file in Files)
        {
            string path = Path.Combine(folder, file);
            if (File.Exists(path))
            {
                using (File.Open(path, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { }
            }
        }
        string app = Path.Combine(folder, "MyVTuber.exe");

        foreach (string arch in new string[] { "x86", "x64" })
        {
            string state = Run(folder, arch, "check");
            if (state == "installed")
            {
                Run(folder, arch, "probe");
                Run(folder, arch, "remove");
                if (Run(folder, arch, "check") != "available")
                    throw new Exception("Windows did not confirm removal of the " + arch +
                        " virtual camera registration. Program files were retained.");
            }
            else if (state == "conflict")
            {
                throw new Exception("The " + arch +
                    " camera registration points into this installation but is not fully owned. " +
                    "It was not removed; program files were retained.");
            }
            else if (state != "available" && state != "occupied")
            {
                throw new Exception("Unexpected " + arch + " camera registration state: " + state);
            }
            else if (state == "occupied")
            {
                warnings.Add("The " + arch + " camera registration belongs to another installation and was left unchanged.");
            }
        }

        DeleteOwnedShortcut(DesktopShortcut, app, warnings);
        DeleteOwnedShortcut(Path.Combine(StartMenuFolder, "MyVTuber Studio.lnk"), app, warnings);
        DeleteOwnedShortcut(Path.Combine(StartMenuFolder, "Uninstall MyVTuber Studio.lnk"),
            Path.Combine(folder, "MyVTuber_Uninstall.exe"), warnings);
        if (Directory.Exists(StartMenuFolder) &&
            Directory.GetFileSystemEntries(StartMenuFolder).Length == 0)
            Directory.Delete(StartMenuFolder);

        if (!keepSettings) RemoveSettings(warnings);
        foreach (string file in Files)
        {
            string path = Path.Combine(folder, file);
            if (File.Exists(path)) File.Delete(path);
        }
        Registry.LocalMachine.DeleteSubKeyTree(Entry, false);
        if (Directory.Exists(folder))
        {
            if (Directory.GetFileSystemEntries(folder).Length == 0)
                Directory.Delete(folder);
            else
                warnings.Add("The installation folder contains files not created by setup and was kept: " + folder);
        }
        return warnings;
    }

    static void RemoveSettings(IList<string> warnings)
    {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (String.IsNullOrWhiteSpace(local))
            throw new Exception("Windows did not provide the current user's Local AppData folder.");
        string folder = Path.Combine(local, SettingsFolder);
        foreach (string name in new string[] { SettingsFile, SettingsFile + ".tmp" })
        {
            string path = Path.Combine(folder, name);
            if (File.Exists(path)) File.Delete(path);
        }
        if (Directory.Exists(folder) && Directory.GetFileSystemEntries(folder).Length == 0)
            Directory.Delete(folder);
        else if (Directory.Exists(folder))
            warnings.Add("Other user files were kept in " + folder);
    }

    static bool ConfirmUninstall(out bool keepSettings)
    {
        keepSettings = true;
        using (Form form = new Form())
        {
            form.Text = "Uninstall MyVTuber Studio";
            form.StartPosition = FormStartPosition.CenterScreen;
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.ClientSize = new Size(480, 185);
            form.MaximizeBox = false;
            form.MinimizeBox = false;
            Label text = new Label {
                Left = 18, Top = 18, Width = 440, Height = 45,
                Text = "Remove MyVTuber Studio and its registered virtual camera component?"
            };
            CheckBox preserve = new CheckBox {
                Left = 18, Top = 74, Width = 440, Height = 25,
                Text = "Keep my user settings (recommended)", Checked = true
            };
            Button remove = new Button {
                Left = 255, Top = 125, Width = 100, Height = 30,
                Text = "Uninstall", DialogResult = DialogResult.OK
            };
            Button cancel = new Button {
                Left = 365, Top = 125, Width = 95, Height = 30,
                Text = "Cancel", DialogResult = DialogResult.Cancel
            };
            form.Controls.AddRange(new Control[] { text, preserve, remove, cancel });
            form.AcceptButton = remove;
            form.CancelButton = cancel;
            if (form.ShowDialog() != DialogResult.OK) return false;
            keepSettings = preserve.Checked;
            return true;
        }
    }

    static void LaunchRemoval()
    {
        string folder = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        string temp = Path.Combine(Path.GetTempPath(),
            "MyVTuber-uninstall-" + Guid.NewGuid().ToString("N") + ".exe");
        File.Copy(Assembly.GetExecutingAssembly().Location, temp);
        ProcessStartInfo info = new ProcessStartInfo(temp,
            "--remove \"" + folder + "\" " + Process.GetCurrentProcess().Id);
        info.UseShellExecute = false;
        if (Process.Start(info) == null)
            throw new Exception("Windows could not start the uninstaller.");
    }

    [STAThread]
    static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try
        {
#if UNINSTALLER
            if (args.Length == 3 && args[0] == "--remove")
            {
                try
                {
                    using (Process parent = Process.GetProcessById(Int32.Parse(args[2])))
                        parent.WaitForExit();
                }
                catch (ArgumentException) { }
                string folder = Normalize(args[1]);
                bool keepSettings;
                if (!ConfirmUninstall(out keepSettings)) return;
                List<string> warnings = Remove(folder, keepSettings);
                string result = "MyVTuber Studio was uninstalled.";
                if (warnings.Count > 0)
                    result += Environment.NewLine + Environment.NewLine +
                        String.Join(Environment.NewLine, warnings.ToArray());
                MessageBox.Show(result, "MyVTuber Studio", MessageBoxButtons.OK,
                    warnings.Count == 0 ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
            }
            else
            {
                LaunchRemoval();
            }
#else
            if (!IsAmd64Windows())
                throw new Exception("MyVTuber Studio requires Windows 10/11 x64.");
            using (Wizard wizard = new Wizard())
                wizard.ShowDialog();
#endif
        }
        catch (Exception e)
        {
            MessageBox.Show(
                "The operation could not be completed. Close MyVTuber Studio and camera applications, then try again.\n\n" +
                e.Message, "MyVTuber Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    sealed class InstallRequest
    {
        public string Folder;
        public bool InstallCamera;
        public bool DesktopShortcut;
        public bool StartMenuShortcut;
        public bool Launch;
    }

    sealed class Wizard : Form
    {
        readonly Panel content = new Panel();
        readonly Label heading = new Label();
        readonly Label description = new Label();
        readonly Button back = new Button();
        readonly Button next = new Button();
        readonly Button cancel = new Button();
        readonly BackgroundWorker worker = new BackgroundWorker();
        int page;
        string folder = DefaultFolder;
        string failure = "";
        InstallRequest request;
        CheckBox licenseAccepted;
        TextBox pathBox;
        CheckBox cameraCheck;
        CheckBox desktopCheck;
        CheckBox startMenuCheck;
        CheckBox launchCheck;
        ProgressBar progress;
        Label progressMessage;

        public Wizard()
        {
            Text = "MyVTuber Studio Setup";
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            ClientSize = new Size(790, 565);
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.White;
            Font = new Font("Segoe UI", 9F);

            Panel banner = new Panel { Dock = DockStyle.Top, Height = 105, BackColor = Color.FromArgb(35, 31, 55) };
            heading.SetBounds(28, 18, 730, 35);
            heading.Font = new Font("Segoe UI", 18F, FontStyle.Bold);
            heading.ForeColor = Color.White;
            description.SetBounds(30, 59, 725, 28);
            description.ForeColor = Color.FromArgb(225, 220, 240);
            banner.Controls.Add(heading);
            banner.Controls.Add(description);
            content.Dock = DockStyle.Fill;
            content.Padding = new Padding(30, 22, 30, 20);
            Panel footer = new Panel { Dock = DockStyle.Bottom, Height = 66, BackColor = Color.FromArgb(245, 245, 248) };
            back.SetBounds(432, 16, 100, 34);
            next.SetBounds(540, 16, 105, 34);
            cancel.SetBounds(653, 16, 105, 34);
            back.Text = "Back";
            next.Text = "Next";
            cancel.Text = "Cancel";
            back.Click += delegate { if (page > 0 && page < 5) ShowPage(page - 1); };
            next.Click += NextClicked;
            cancel.Click += delegate { Close(); };
            footer.Controls.AddRange(new Control[] { back, next, cancel });
            Controls.Add(content);
            Controls.Add(footer);
            Controls.Add(banner);

            worker.WorkerReportsProgress = true;
            worker.DoWork += delegate(object sender, DoWorkEventArgs e) {
                InstallRequest install = (InstallRequest)e.Argument;
                Install(install, (BackgroundWorker)sender);
            };
            worker.ProgressChanged += delegate(object sender, ProgressChangedEventArgs e) {
                if (progress != null) progress.Value = Math.Max(0, Math.Min(100, e.ProgressPercentage));
                if (progressMessage != null) progressMessage.Text = (string)e.UserState;
            };
            worker.RunWorkerCompleted += delegate(object sender, RunWorkerCompletedEventArgs e) {
                if (e.Error != null)
                {
                    failure = e.Error.GetBaseException().Message;
                    ShowPage(7);
                }
                else
                {
                    ShowPage(6);
                }
            };
            ShowPage(0);
        }

        void ShowPage(int selected)
        {
            page = selected;
            content.Controls.Clear();
            licenseAccepted = null;
            pathBox = null;
            cameraCheck = null;
            desktopCheck = null;
            startMenuCheck = null;
            launchCheck = null;
            progress = null;
            progressMessage = null;
            back.Visible = page > 0 && page < 5;
            back.Enabled = page > 0 && page < 5;
            cancel.Visible = page < 5;
            cancel.Enabled = page < 5;
            next.Visible = page != 5;
            next.Enabled = true;

            if (page == 0)
            {
                heading.Text = "Welcome to MyVTuber Studio";
                description.Text = "A PNG character studio with a Unity Capture virtual camera.";
                AddText("This wizard installs the application and any selected components.",
                    0, 0, 700, 50, 13F);
                AddText("Close MyVTuber Studio and camera applications before installing or uninstalling.",
                    0, 70, 700, 45, 10F);
            }
            else if (page == 1)
            {
                heading.Text = "Before you begin";
                description.Text = "Review the installation details.";
                AddText("MyVTuber Studio is installed for all users in the selected folder. " +
                    "The setup registers a DirectShow virtual-camera component in Windows only if you select it.",
                    0, 0, 700, 90, 12F);
                AddText("The component is a user-mode Unity Capture filter, not a kernel or physical-camera driver. " +
                    "The application and component are designed for Windows 10/11 x64. Setup requires administrator rights.",
                    0, 105, 700, 110, 10F);
                if (InstalledFolder() != null)
                    AddText("An existing installation was found. Uninstall it from Windows Settings before continuing; " +
                        "its user settings can be kept.", 0, 240, 700, 60, 10F);
            }
            else if (page == 2)
            {
                heading.Text = "License terms";
                description.Text = "The project license is shown below. No separate EULA is added.";
                string html;
                using (Stream input = Assembly.GetExecutingAssembly().GetManifestResourceStream("license.html"))
                {
                    if (input == null) throw new Exception("The project license page is missing from the installer.");
                    using (StreamReader reader = new StreamReader(input))
                        html = reader.ReadToEnd();
                }
                WebBrowser browser = new WebBrowser {
                    Left = 0, Top = 0, Width = 700, Height = 300,
                    ScriptErrorsSuppressed = true, IsWebBrowserContextMenuEnabled = false,
                    AllowNavigation = false, DocumentText = html
                };
                licenseAccepted = new CheckBox {
                    Left = 0, Top = 312, Width = 700, Height = 30,
                    Text = "I accept the project license terms."
                };
                content.Controls.Add(browser);
                content.Controls.Add(licenseAccepted);
            }
            else if (page == 3)
            {
                heading.Text = "Choose an installation folder";
                description.Text = "Select where MyVTuber Studio program files will be installed.";
                AddText("Installation folder:", 0, 5, 700, 25, 10F);
                pathBox = new TextBox { Left = 0, Top = 35, Width = 560, Height = 28, Text = folder };
                Button browse = new Button { Left = 570, Top = 33, Width = 120, Height = 30, Text = "Browse…" };
                browse.Click += delegate {
                    using (FolderBrowserDialog dialog = new FolderBrowserDialog())
                    {
                        dialog.Description = "Select a local installation folder";
                        dialog.SelectedPath = Directory.Exists(pathBox.Text)
                            ? pathBox.Text : Path.GetDirectoryName(pathBox.Text);
                        if (dialog.ShowDialog(this) == DialogResult.OK) pathBox.Text = dialog.SelectedPath;
                    }
                };
                content.Controls.Add(pathBox);
                content.Controls.Add(browse);
                AddText("The folder must be on a local drive and empty. Existing user settings are stored separately " +
                    "in Local AppData and are not replaced by setup.", 0, 85, 700, 70, 10F);
            }
            else if (page == 4)
            {
                heading.Text = "Select components";
                description.Text = "Choose the optional components and shortcuts to install.";
                AddText("Required", 0, 0, 680, 24, 11F);
                CheckBox application = new CheckBox {
                    Left = 0, Top = 28, Width = 680, Height = 28,
                    Text = "MyVTuber Studio application (required)", Checked = true, Enabled = false
                };
                cameraCheck = new CheckBox {
                    Left = 0, Top = 70, Width = 680, Height = 42,
                    Text = "Unity Capture virtual camera (for 32-bit and 64-bit camera applications)",
                    Checked = true
                };
                desktopCheck = new CheckBox {
                    Left = 0, Top = 125, Width = 680, Height = 28,
                    Text = "Create a desktop shortcut", Checked = true
                };
                startMenuCheck = new CheckBox {
                    Left = 0, Top = 163, Width = 680, Height = 28,
                    Text = "Create Start Menu shortcuts", Checked = true
                };
                launchCheck = new CheckBox {
                    Left = 0, Top = 201, Width = 680, Height = 28,
                    Text = "Launch MyVTuber Studio when setup finishes", Checked = true
                };
                AddText("The virtual camera component registers a Windows DirectShow filter and can be skipped. " +
                    "The application still installs, but virtual-camera output will be unavailable.", 0, 250, 690, 70, 9.5F);
                content.Controls.AddRange(new Control[] {
                    application, cameraCheck, desktopCheck, startMenuCheck, launchCheck
                });
            }
            else if (page == 5)
            {
                heading.Text = "Installing MyVTuber Studio";
                description.Text = "Please wait while setup installs the selected components.";
                progressMessage = new Label { Left = 0, Top = 30, Width = 700, Height = 45 };
                progress = new ProgressBar {
                    Left = 0, Top = 85, Width = 700, Height = 24,
                    Minimum = 0, Maximum = 100, Style = ProgressBarStyle.Continuous
                };
                content.Controls.Add(progressMessage);
                content.Controls.Add(progress);
                next.Visible = false;
                back.Visible = false;
                cancel.Visible = false;
                ControlBox = false;
            }
            else if (page == 6)
            {
                ControlBox = true;
                heading.Text = "Setup complete";
                description.Text = "MyVTuber Studio has been installed.";
                AddText("You can open the application from the selected shortcuts.",
                    0, 0, 700, 55, 12F);
                if (request != null && request.InstallCamera)
                    AddText("The virtual camera component was registered for 32-bit and 64-bit camera applications.",
                        0, 65, 700, 45, 10F);
                launchCheck = new CheckBox {
                    Left = 0, Top = 140, Width = 690, Height = 30,
                    Text = "Launch MyVTuber Studio now",
                    Checked = request != null && request.Launch
                };
                content.Controls.Add(launchCheck);
                next.Text = "Finish";
                next.Visible = true;
                next.Enabled = true;
                back.Visible = false;
                cancel.Visible = false;
            }
            else
            {
                ControlBox = true;
                heading.Text = "Setup could not finish";
                description.Text = "No success is reported because one or more steps failed.";
                AddText(failure, 0, 0, 700, 180, 10F);
                AddText("Review the error above. Setup will not remove registrations or files it cannot verify as its own.",
                    0, 205, 700, 60, 10F);
                next.Text = "Close";
                next.Visible = true;
                back.Visible = false;
                cancel.Visible = false;
            }

            if (page < 6) next.Text = "Next";
        }

        Label AddText(string text, int x, int y, int width, int height, float size)
        {
            Label label = new Label {
                Left = x, Top = y, Width = width, Height = height,
                Text = text, AutoSize = false, Font = new Font("Segoe UI", size),
                ForeColor = Color.FromArgb(45, 45, 55)
            };
            content.Controls.Add(label);
            return label;
        }

        void NextClicked(object sender, EventArgs e)
        {
            if (page == 2 && (licenseAccepted == null || !licenseAccepted.Checked))
            {
                MessageBox.Show(this, "Accept the project license terms to continue.",
                    Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            if (page == 3)
            {
                try
                {
                    folder = Normalize(pathBox.Text);
                    if (InstalledFolder() != null)
                        throw new Exception("Uninstall the existing version from Windows Settings before continuing.");
                    if (Directory.Exists(folder) && Directory.GetFileSystemEntries(folder).Length != 0)
                        throw new Exception("Choose an empty installation folder.");
                }
                catch (Exception ex)
                {
                    MessageBox.Show(this, ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
            }
            if (page == 4)
            {
                request = new InstallRequest {
                    Folder = folder,
                    InstallCamera = cameraCheck.Checked,
                    DesktopShortcut = desktopCheck.Checked,
                    StartMenuShortcut = startMenuCheck.Checked,
                    Launch = launchCheck.Checked
                };
                ShowPage(5);
                worker.RunWorkerAsync(request);
                return;
            }
            if (page == 6)
            {
                if (launchCheck.Checked)
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo(
                            Path.Combine(folder, "MyVTuber.exe")) { UseShellExecute = true });
                    }
                    catch (Exception ex)
                    {
                        MessageBox.Show(this, "Setup succeeded, but the application could not be launched.\n\n" +
                            ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    }
                }
                Close();
                return;
            }
            if (page == 7)
            {
                Close();
                return;
            }
            ShowPage(page + 1);
        }
    }
}
