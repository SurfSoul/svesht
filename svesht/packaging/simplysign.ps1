# Logs Certum's SimplySign Desktop in on a Windows build machine, so that signtool can use the owner's "Open Source Code
# Signing in the Cloud" certificate. PowerShell 7, 64-bit Windows.
#
# Why this exists: the certificate's private key never leaves Certum's cloud. Certum gives no command or API to log in;
# the supported way is SimplySign Desktop, which shows the cloud key as a smart card in this user's certificate store
# after a login with the account e-mail and a six-digit code from the SimplySign phone app. A build machine has no phone,
# so the code is computed here from the seed inside the activation QR code (RFC 6238; SimplySign uses HMAC-SHA256, six
# digits, 30 seconds) and typed into the login window. Other open-source projects do the same
# (jay0lee/certum-cloud-code-sign, maddada/Ghostex); this is Свещ's own script, so that no outside code sees the seed.
# It is unofficial: it drives a window, and can break when Certum changes SimplySign Desktop. SIGNING.md has the fallback.
#
#   -SelfTest  check the code arithmetic against RFC 6238's published examples. No network, no secrets; every build runs it.
#   -Install   download SimplySign Desktop at the pinned version, check its SHA-256 and that Asseco signed it, install it.
#   -Probe     open the login window, write down what it shows and take one picture. Types nothing, needs no secrets.
#   -Login     log in (two attempts at most, so a wrong seed cannot lock the account), wait for the certificate, and hand
#              SIGNTOOL and SVESHT_SIGN_THUMBPRINT to the following steps through GITHUB_ENV.
#   -Logout    stop SimplySign Desktop; the certificate leaves the store.
#
# -Login reads from the environment, and from nowhere else:
#   CERTUM_EMAIL      the SimplySign account's e-mail
#   CERTUM_TOTP       the otpauth://totp/... text from the activation QR code (preferred: it states its own settings),
#                     or only its secret= value
#   CERTUM_CERT_SHA1  optional: the certificate's SHA-1 thumbprint. Without it the one Certum code-signing certificate
#                     that the login brought is used, and its thumbprint is printed so it can be pinned.
# The seed and the codes are never printed, and are given to GitHub's log masking as well. Whoever holds the e-mail and
# the seed can sign as the owner, so they live only in the `signing` environment (SIGNING.md).
param([switch]$SelfTest, [switch]$Install, [switch]$Probe, [switch]$Login, [switch]$Logout)
$ErrorActionPreference = 'Stop'

$Version = '9.4.5.95'
$MsiSha256 = '6309e8b46f1f4e786288e777aef515a2c30d885165b71a21191e9941badebd6b'
$MsiUrl = "https://files.certum.eu/software/SimplySignDesktop/Windows/$Version/SimplySignDesktop-$Version-64-bit-en.msi"
$Exe = 'C:\Program Files\Certum\SimplySign Desktop\SimplySignDesktop.exe'
$Temp = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { [IO.Path]::GetTempPath() }
$Notes = Join-Path $Temp 'simplysign-notes'   # the picture and the install log, for a failed run's artifact

# ---- the one-time code ----------------------------------------------------------------------------------------------

function ConvertFrom-Base32([string]$Text) {
    $Letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
    $Clean = ($Text -replace '[\s=-]', '').ToUpperInvariant()
    if (-not $Clean) { throw 'The seed is empty' }
    $Out = [System.Collections.Generic.List[byte]]::new()
    $Buffer = 0; $Bits = 0
    foreach ($Char in $Clean.ToCharArray()) {
        $Index = $Letters.IndexOf($Char)
        if ($Index -lt 0) { throw 'The seed is not base32 text' }   # never echo the text itself
        $Buffer = (($Buffer -shl 5) -bor $Index) -band 0xFFFF
        $Bits += 5
        if ($Bits -ge 8) { $Bits -= 8; $Out.Add([byte](($Buffer -shr $Bits) -band 0xFF)) }
    }
    return , $Out.ToArray()
}

# A bare secret gets SimplySign's settings; an otpauth:// text carries its own.
function Read-Seed([string]$Value) {
    $Seed = @{ Hash = 'SHA256'; Digits = 6; Period = 30; Secret = $Value.Trim() }
    if ($Seed.Secret -like 'otpauth://*') {
        $Query = ([Uri]$Seed.Secret).Query.TrimStart('?')
        $Seed.Secret = $null
        foreach ($Pair in $Query -split '&') {
            $Name, $Raw = $Pair -split '=', 2
            $Text = [Uri]::UnescapeDataString("$Raw")
            switch ($Name.ToLowerInvariant()) {
                'secret' { $Seed.Secret = $Text }
                'algorithm' { $Seed.Hash = $Text.ToUpperInvariant() -replace '-', '' }
                'digits' { $Seed.Digits = [int]$Text }
                'period' { $Seed.Period = [int]$Text }
            }
        }
        if (-not $Seed.Secret) { throw 'The otpauth text has no secret= part' }
    }
    if ($Seed.Hash -notin 'SHA1', 'SHA256', 'SHA512') { throw "Unknown code algorithm $($Seed.Hash)" }
    if ($Seed.Digits -lt 6 -or $Seed.Digits -gt 8 -or $Seed.Period -lt 15) { throw 'Unusual digits or period in the otpauth text' }
    return $Seed
}

function Get-Code([byte[]]$Key, [string]$Hash, [int]$Digits, [long]$Step) {
    $Mac = switch ($Hash) {
        'SHA1' { [Security.Cryptography.HMACSHA1]::new($Key) }
        'SHA256' { [Security.Cryptography.HMACSHA256]::new($Key) }
        'SHA512' { [Security.Cryptography.HMACSHA512]::new($Key) }
    }
    try {
        $Counter = [BitConverter]::GetBytes([long]$Step)
        if ([BitConverter]::IsLittleEndian) { [Array]::Reverse($Counter) }
        $Sum = $Mac.ComputeHash($Counter)
    }
    finally { $Mac.Dispose() }
    $At = $Sum[$Sum.Length - 1] -band 0x0F
    $Number = (([int]($Sum[$At] -band 0x7F)) -shl 24) -bor ([int]$Sum[$At + 1] -shl 16) -bor ([int]$Sum[$At + 2] -shl 8) -bor [int]$Sum[$At + 3]
    return ($Number % [int][Math]::Pow(10, $Digits)).ToString().PadLeft($Digits, '0')
}

# RFC 6238, appendix B (eight digits, 30 seconds), and RFC 4648's base32. A mistake above stops here, not at Certum's door.
function Test-Code {
    $Known = @(
        @{ Hash = 'SHA1'; Key = '12345678901234567890'; Time = 59; Code = '94287082' },
        @{ Hash = 'SHA256'; Key = '12345678901234567890123456789012'; Time = 59; Code = '46119246' },
        @{ Hash = 'SHA256'; Key = '12345678901234567890123456789012'; Time = 1111111109; Code = '68084774' },
        @{ Hash = 'SHA256'; Key = '12345678901234567890123456789012'; Time = 20000000000; Code = '77737706' },
        @{ Hash = 'SHA512'; Key = '1234567890123456789012345678901234567890123456789012345678901234'; Time = 59; Code = '90693936' }
    )
    foreach ($One in $Known) {
        $Got = Get-Code ([Text.Encoding]::ASCII.GetBytes($One.Key)) $One.Hash 8 ([long][Math]::Floor($One.Time / 30))
        if ($Got -ne $One.Code) { throw "Code self-test failed: $($One.Hash) at $($One.Time)" }
    }
    if ([Text.Encoding]::ASCII.GetString((ConvertFrom-Base32 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ')) -ne '12345678901234567890') { throw 'Base32 self-test failed' }
    $Uri = Read-Seed 'otpauth://totp/Example:someone?secret=GEZDGNBVGY3TQOJQ&algorithm=SHA256&digits=6&period=30&issuer=Example'
    if ($Uri.Secret -ne 'GEZDGNBVGY3TQOJQ' -or $Uri.Hash -ne 'SHA256' -or $Uri.Digits -ne 6 -or $Uri.Period -ne 30) { throw 'otpauth self-test failed' }
    if ((Read-Seed ' GEZDGNBVGY3TQOJQ ').Hash -ne 'SHA256') { throw 'Bare-secret self-test failed' }
    Write-Host 'code self-test OK (RFC 6238 examples for SHA-1, SHA-256 and SHA-512; base32; otpauth text)'
}

function Hide([string]$Value) { if ($Value -and $env:GITHUB_ACTIONS) { Write-Host "::add-mask::$Value" } }

# ---- SimplySign Desktop ---------------------------------------------------------------------------------------------

function Install-Desktop {
    if (Test-Path -LiteralPath $Exe) { Write-Host 'SimplySign Desktop is already installed'; return }
    New-Item -ItemType Directory -Force -Path $Notes | Out-Null
    $Msi = Join-Path $Temp "SimplySignDesktop-$Version.msi"
    for ($Try = 1; ; $Try++) {
        try { Invoke-WebRequest -Uri $MsiUrl -OutFile $Msi -UseBasicParsing; break }
        catch {
            if ($Try -ge 3) { throw "Could not download SimplySign Desktop ${Version}: $($_.Exception.Message)" }
            Start-Sleep -Seconds (5 * $Try)
        }
    }
    $Got = (Get-FileHash -Algorithm SHA256 -LiteralPath $Msi).Hash.ToLowerInvariant()
    if ($Got -ne $MsiSha256) { throw "SimplySign Desktop $Version is not the expected file: SHA-256 $Got, expected $MsiSha256. Check Certum's file before changing the pin." }
    $Signed = Get-AuthenticodeSignature -LiteralPath $Msi
    if ($Signed.Status -ne 'Valid' -or $Signed.SignerCertificate.Subject -notmatch 'Asseco') {
        throw "The SimplySign Desktop installer is not validly signed by Asseco: $($Signed.Status), $($Signed.SignerCertificate.Subject)"
    }
    $Log = Join-Path $Notes 'install.log'
    $Run = Start-Process -FilePath msiexec.exe -ArgumentList '/i', "`"$Msi`"", '/qn', '/norestart', '/l*', "`"$Log`"" -Wait -PassThru -NoNewWindow
    if ($Run.ExitCode -notin 0, 3010) { throw "Installing SimplySign Desktop failed: msiexec exit code $($Run.ExitCode) (log in the run's notes)" }
    if (-not (Test-Path -LiteralPath $Exe)) { throw "SimplySign Desktop is not at $Exe after installing" }
    Remove-Item -LiteralPath $Msi -Force
    Write-Host "installed SimplySign Desktop $Version (SHA-256 and Asseco's signature checked)"
}

function Use-Desktop {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing, UIAutomationClient, UIAutomationTypes
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class SveshtWin {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr w);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr w, int how);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr w, out uint pid);
    [DllImport("user32.dll")] public static extern void keybd_event(byte key, byte scan, uint flags, UIntPtr extra);
}
'@
}

function Get-LoginWindow {
    Get-Process -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 -and ($_.ProcessName -like '*SimplySign*' -or $_.MainWindowTitle -like '*SimplySign*') } |
        Select-Object -First 1
}

function Get-FocusName {
    $Id = [uint32]0
    [SveshtWin]::GetWindowThreadProcessId([SveshtWin]::GetForegroundWindow(), [ref]$Id) | Out-Null
    return (Get-Process -Id $Id -ErrorAction SilentlyContinue).ProcessName
}

# Brings the login window to the front. True only when it really has the keyboard: nothing is typed otherwise, because
# keys typed into some other window would put the e-mail and a code where they do not belong.
function Set-Focus {
    for ($Round = 1; $Round -le 8; $Round++) {
        $Window = Get-LoginWindow
        if (-not $Window) { return $false }
        if ((Get-FocusName) -like '*SimplySign*') { return $true }
        [SveshtWin]::ShowWindow($Window.MainWindowHandle, 9) | Out-Null
        [SveshtWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)   # an Alt press: Windows then lets a background program take the front
        [SveshtWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
        [SveshtWin]::SetForegroundWindow($Window.MainWindowHandle) | Out-Null
        try { (New-Object -ComObject WScript.Shell).AppActivate($Window.Id) | Out-Null } catch { }
        Start-Sleep -Milliseconds 700
    }
    return ((Get-FocusName) -like '*SimplySign*')
}

# What the window says, for the log: labels and messages only. SimplySign shows what was typed as element names, so
# anything with an @ or a run of digits is left out, and so the e-mail and the codes never reach the log.
function Write-WindowText([string]$When) {
    $Window = Get-LoginWindow
    if (-not $Window) { Write-Host "[$When] no SimplySign window"; return }
    try {
        $Root = [System.Windows.Automation.AutomationElement]::FromHandle($Window.MainWindowHandle)
        $Names = $Root.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition) |
            Where-Object { $_.Current.ControlType -ne [System.Windows.Automation.ControlType]::Edit -and $_.Current.Name -and $_.Current.Name -notmatch '@|\d{4,}' } |
            ForEach-Object { $_.Current.Name } | Select-Object -Unique -First 25
        Write-Host "[$When] SimplySign window '$($Window.MainWindowTitle)' shows: $($Names -join ' | ')"
    }
    catch { Write-Host "[$When] could not read the SimplySign window: $($_.Exception.Message)" }
    Write-Host "[$When] the keyboard is with: $(Get-FocusName)"
}

# Only ever called before anything is typed.
function Save-Picture([string]$Name) {
    try {
        New-Item -ItemType Directory -Force -Path $Notes | Out-Null
        $Area = [System.Windows.Forms.SystemInformation]::VirtualScreen
        $Image = [System.Drawing.Bitmap]::new($Area.Width, $Area.Height)
        $Draw = [System.Drawing.Graphics]::FromImage($Image)
        $Draw.CopyFromScreen($Area.Left, $Area.Top, 0, 0, $Image.Size)
        $Image.Save((Join-Path $Notes "$Name.png"), [System.Drawing.Imaging.ImageFormat]::Png)
        $Draw.Dispose(); $Image.Dispose()
    }
    catch { Write-Host "no picture ($Name): $($_.Exception.Message)" }
}

# The first start only puts SimplySign in the tray; a second start shows the login window.
function Open-LoginWindow {
    if (-not (Test-Path -LiteralPath $Exe)) { throw 'SimplySign Desktop is not installed (run -Install first)' }
    try { (New-Object -ComObject Shell.Application).MinimizeAll() } catch { }
    for ($Start = 1; $Start -le 5 -and -not (Get-LoginWindow); $Start++) {
        Start-Process -FilePath $Exe
        $Until = [DateTime]::UtcNow.AddSeconds(15)
        while ([DateTime]::UtcNow -lt $Until -and -not (Get-LoginWindow)) { Start-Sleep -Seconds 2 }
    }
    if (-not (Get-LoginWindow)) { Save-Picture 'no-login-window'; throw 'SimplySign Desktop did not open its login window' }
}

function Send-Text([string]$Text) {   # SendKeys reads + ^ % ~ ( ) { } [ ] as commands
    [System.Windows.Forms.SendKeys]::SendWait(($Text -replace '([+^%~(){}\[\]])', '{$1}'))
}

# The step number of a code that still has at least 15 of its seconds left, waiting for the next one if need be.
function Wait-FreshStep([int]$Period) {
    while ($true) {
        $Now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        $Left = $Period - ($Now % $Period)
        if ($Left -ge 15) { return [long][Math]::Floor($Now / $Period) }
        Start-Sleep -Seconds $Left
    }
}

# The certificate the login brought: the pinned one, or else the only Certum code-signing certificate with a key.
function Find-Certificate([string]$Thumbprint) {
    $Mine = @(Get-ChildItem Cert:\CurrentUser\My -ErrorAction SilentlyContinue | Where-Object { $_.HasPrivateKey })
    if ($Thumbprint) { return $Mine | Where-Object { $_.Thumbprint -eq $Thumbprint } | Select-Object -First 1 }
    $Fit = @($Mine | Where-Object { $_.Issuer -match 'Certum' -and ($_.EnhancedKeyUsageList | Where-Object { $_.ObjectId -eq '1.3.6.1.5.5.7.3.3' }) -and $_.NotAfter -gt (Get-Date) })
    if ($Fit.Count -gt 1) { throw "The login brought $($Fit.Count) Certum code-signing certificates; name one in CERTUM_CERT_SHA1: $(($Fit | ForEach-Object { $_.Thumbprint }) -join ', ')" }
    return $Fit | Select-Object -First 1
}

function Find-Signtool {   # the 64-bit one: SimplySign's smart-card driver is 64-bit
    $All = @(Get-ChildItem 'C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe' -ErrorAction SilentlyContinue) |
        Sort-Object { [version]($_.Directory.Parent.Name -replace '[^0-9.]', '') } -Descending
    if (-not $All) { throw 'No 64-bit signtool.exe in the Windows SDK' }
    return $All[0].FullName
}

function Invoke-Probe {
    Use-Desktop
    Open-LoginWindow
    $Focused = Set-Focus
    Write-WindowText 'probe'
    Save-Picture 'login-window'
    Write-Host "probe: the login window opened; it $(if ($Focused) { 'took' } else { 'did NOT take' }) the keyboard; signtool: $(Find-Signtool)"
    if (-not $Focused) { throw 'The login window opened but could not be brought to the front, so a login would not be typed' }
}

function Invoke-Login {
    $Email = "$env:CERTUM_EMAIL".Trim()
    $Totp = "$env:CERTUM_TOTP".Trim()
    $Pinned = ("$env:CERTUM_CERT_SHA1" -replace '[^0-9A-Fa-f]', '').ToUpperInvariant()
    if (-not $Email -or -not $Totp) { throw 'CERTUM_EMAIL and CERTUM_TOTP are not set: add them to the `signing` environment (svesht/packaging/SIGNING.md)' }
    if ($Pinned -and $Pinned.Length -ne 40) { throw 'CERTUM_CERT_SHA1 is not a 40-digit SHA-1 thumbprint' }
    Hide $Email; Hide $Totp
    $Seed = Read-Seed $Totp
    Hide $Seed.Secret
    $Key = ConvertFrom-Base32 $Seed.Secret
    Test-Code
    Use-Desktop
    if (Find-Certificate $Pinned) { throw 'A matching certificate is in the store before any login; refusing to guess which one the login brings' }
    Open-LoginWindow
    Write-WindowText 'before login'
    Save-Picture 'before-typing'

    $Certificate = $null
    try {
        for ($Attempt = 1; $Attempt -le 2 -and -not $Certificate; $Attempt++) {
            if ($Attempt -gt 1) {
                Write-Host 'the first login did not bring the certificate; one more try with a new code'
                if (Set-Focus) { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep -Milliseconds 500 }   # close a message box, if any
                if (-not (Get-LoginWindow)) { Open-LoginWindow }
            }
            $Focused = Set-Focus
            $Step = Wait-FreshStep $Seed.Period
            if (-not $Focused -or (Get-FocusName) -notlike '*SimplySign*') { $Focused = Set-Focus; $Step = Wait-FreshStep $Seed.Period }
            if (-not $Focused -or (Get-FocusName) -notlike '*SimplySign*') {
                Write-Host "attempt ${Attempt}: the login window does not have the keyboard ($(Get-FocusName) has it); nothing typed"
                continue
            }
            $Code = Get-Code $Key $Seed.Hash $Seed.Digits $Step
            Hide $Code
            # The caret starts in the e-mail field; after a failed attempt it may be in the code field, hence the step back.
            # End and Backspaces clear what an earlier attempt left (no Ctrl+A: select-all is not sure to reach this window).
            if ($Attempt -gt 1) { [System.Windows.Forms.SendKeys]::SendWait('+{TAB}') }
            [System.Windows.Forms.SendKeys]::SendWait('{END}{BACKSPACE 100}')
            Send-Text $Email
            [System.Windows.Forms.SendKeys]::SendWait('{TAB}{END}{BACKSPACE 20}')
            Send-Text $Code
            [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
            $Code = $null
            Write-Host "attempt ${Attempt}: login sent; waiting for the certificate"
            $Until = [DateTime]::UtcNow.AddSeconds(90)
            while ([DateTime]::UtcNow -lt $Until -and -not ($Certificate = Find-Certificate $Pinned)) { Start-Sleep -Seconds 3 }
            if (-not $Certificate) { Write-WindowText "attempt $Attempt, no certificate" }
        }
    }
    finally { [Array]::Clear($Key, 0, $Key.Length) }
    if (-not $Certificate) {
        throw 'SimplySign Desktop did not bring the certificate after two logins. The lines above say what its window showed. If it names a wrong code or user, the seed or the e-mail in the `signing` environment is wrong (SIGNING.md).'
    }
    $Signtool = Find-Signtool
    Write-Host "certificate: $($Certificate.Subject)"
    Write-Host "thumbprint:  $($Certificate.Thumbprint)   valid until $($Certificate.NotAfter.ToString('yyyy-MM-dd'))"
    if (-not $Pinned) { Write-Host 'To pin it, add this thumbprint as the variable CERTUM_CERT_SHA1 in the `signing` environment.' }
    if ($env:GITHUB_ENV) {
        Add-Content -LiteralPath $env:GITHUB_ENV -Value "SIGNTOOL=$Signtool"
        Add-Content -LiteralPath $env:GITHUB_ENV -Value "SVESHT_SIGN_THUMBPRINT=$($Certificate.Thumbprint)"
    }
}

function Invoke-Logout {
    Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like '*SimplySign*' } | ForEach-Object {
        try { $_.CloseMainWindow() | Out-Null } catch { }
        Start-Sleep -Seconds 1
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host 'SimplySign Desktop stopped'
}

if (-not ($SelfTest -or $Install -or $Probe -or $Login -or $Logout)) { throw 'Give one of -SelfTest, -Install, -Probe, -Login, -Logout' }
if ($SelfTest) { Test-Code }
if ($Install) { Install-Desktop }
if ($Probe) { Invoke-Probe }
if ($Login) { Invoke-Login }
if ($Logout) { Invoke-Logout }
