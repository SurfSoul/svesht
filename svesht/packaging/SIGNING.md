# Signing Свещ's installers

Signing is off until the keys exist, and then happens only in a run the owner starts by hand with "sign" (Mac) or
"sign_windows" (Windows) ticked (GitHub, Actions, "Свещ installers", Run workflow). A push never signs. Keys are never committed, pasted into a chat or mailed.

The keys go into a GitHub **environment** named `signing`, not into plain repository secrets: Settings, Environments, New
environment, `signing`. There, before adding any secret:

- Required reviewers: add yourself, so every signing run waits for your own approval.
- Deployment branches and tags: Selected branches, `svesht` only, so no work branch can sign.

Then add the secrets under "Environment secrets" on that page. In the workflow each secret is handed only to the one step that
uses it, the actions are pinned to exact commits, and there is no pull-request trigger, so an outsider's pull request can
never reach them.

Prices and rules below were checked on 21 and 23 December 2026. Check them again before paying.

## Mac: Apple Developer ID and notarisation

Cost: Apple Developer Program, 99 USD a year, as an individual. The certificate carries the owner's legal name.

What it gives: the `.dmg` opens with no "Not Opened" warning, also with no internet (Apple's answer is stapled to the image).

Only the owner can do these:

1. Enrol at https://developer.apple.com/programs/enroll/ as an individual (an Apple Account with two-factor authentication;
   Apple may ask for an identity document). Wait for Apple's confirmation.
2. On the Mac: Keychain Access, menu Keychain Access, Certificate Assistant, Request a Certificate From a Certificate Authority;
   save the request to disk.
3. At https://developer.apple.com/account/resources/certificates/add choose **Developer ID Application**, upload the request,
   download the certificate and double-click it so it lands in the keychain.
4. In Keychain Access, My Certificates: right-click "Developer ID Application: ...", Export, format `.p12`, with a new password.
5. At https://account.apple.com, Sign-In and Security, App-Specific Passwords: make one named `svesht-notary`.
6. Add five secrets to the `signing` environment (see above):

   | Secret | Value |
   | --- | --- |
   | `MACOS_CERT_P12_BASE64` | the `.p12` as text: `base64 -i ~/Desktop/svesht.p12 \| pbcopy`, then paste |
   | `MACOS_CERT_PASSWORD` | the password from step 4 |
   | `APPLE_ID` | the Apple Account's email |
   | `APPLE_APP_PASSWORD` | the password from step 5 |
   | `APPLE_TEAM_ID` | the ten characters under Membership details at https://developer.apple.com/account |

7. Delete the `.p12` from the Desktop, or keep it somewhere safe and offline.

A run started by hand with "sign" ticked then signs the app with the hardened runtime (`svesht.entitlements`: the microphone for
spoken questions, and in-memory call stubs for Python's bridge to macOS), signs the image, sends it to Apple, staples the
answer and checks it with `spctl`. `signing.txt` in the run's files says what was done. All five are needed: a signing run stops if one is missing.

Not yet tried with a real certificate: the first signed run may show that an entitlement is missing.

## Windows

| Option | Cost | For a private person in the EU | Notes |
| --- | --- | --- | --- |
| Certum Open Source Code Signing, in the cloud (SimplySign) | 49 EUR a year | Only once the repository is public | The certificate names "Open Source Developer, <legal name>". Certum checks an identity document and a utility bill, and asks for the project's address: "The project must be publicly available and indicate clearly the subscriber's relationship with the project", or no certificate is issued (support.certum.eu, Code Signing required documents, read 23 Dec 2026). Revoked if used for software sold commercially. |
| Certum Standard Code Signing, in the cloud | 209 EUR a year | Yes | For an individual: identity document and a utility bill; no public project needed. |
| SignPath Foundation | free | Not now | The repository must be public, the project already released and known, every release approved by hand; they decide. Worth asking once the repository is public. |
| Microsoft Artifact Signing | 9,99 USD a month | No | Private persons only in the US and Canada; organisations in the EU may. |

Chosen (D32): Certum's Open Source certificate in the cloud. The repository is public since 23 December 2026 and the owner
bought the certificate that day; Certum issued it on 31 December 2026, valid for one year.

A new certificate does not silence SmartScreen at once: the blue window then names the publisher, and it stops appearing as
downloads build the certificate's reputation.

### How the build signs with the Certum certificate

The private key stays in Certum's cloud. Certum gives no command or API to reach it: its program SimplySign Desktop shows the
key as a smart card on the computer after a login with the account's e-mail and a six-digit code from the SimplySign phone
app. A GitHub machine has no phone, so `simplysign.ps1` computes the same code from the **seed**, the text inside the
activation QR code, and types it into the login window. Other open-source projects do this too; it is not an official
Certum interface and can stop working when Certum changes its program. Then the fallback below still works.

Whoever has the e-mail and the seed can sign programs in the owner's name, without his phone. So:

- they exist in one place only, the `signing` environment, and are never pasted into a chat, a file in the repository or a mail;
- the signing job (`windows-sign`) is separate from the build job: it takes the finished app folder, checks out the
  scripts, and runs nothing from pip, PyInstaller or the C++ build; the secrets reach one step, the login;
- the script is Свещ's own (no outside action sees the seed), and Certum's program is downloaded at a pinned version, with
  its SHA-256 and Asseco's signature checked;
- at most two login attempts in a run, so a wrong seed cannot lock the account; the session ends with the job.

If the seed may have leaked: ask Certum for a new activation (their "regain access" e-mails), which gives a new QR code and
replaces the seed; scan it on the phone, and replace `CERTUM_TOTP`. If a wrong file was signed, ask Certum to revoke the certificate.

### What only the owner can do

1. Finish Certum's activation and identity check. Install the SimplySign app on the phone.
2. **When the activation page shows the QR code, save it before closing the page**: a screenshot, kept offline (not in
   a cloud photo album). It is shown once. Scan it with the phone app as Certum says.
3. Read the text inside the QR code with a QR reader that works offline, on your own computer or phone. The text starts
   with `otpauth://totp/`. Do not upload the picture to a QR website.
4. In the repository: Settings, Environments, `signing` (set up as at the top of this page). Add:

   | Name | Kind | Value |
   | --- | --- | --- |
   | `CERTUM_EMAIL` | Environment secret | the e-mail of the SimplySign account |
   | `CERTUM_TOTP` | Environment secret | the whole `otpauth://totp/...` text from step 3 |
   | `CERTUM_CERT_SHA1` | Environment variable, optional | the certificate's SHA-1 thumbprint; the first signed run prints it |

5. Actions, "Свещ installers", Run workflow, branch `svesht`, tick "sign_windows". Approve the run when GitHub asks.
   The signed installer is the run's file `svesht-windows-signed`; `signing.txt` in it names the certificate.

If you did not save the QR code: the phone alone cannot give the seed. Either ask Certum for a new activation and save
the code this time, or sign by hand as below.

To see beforehand whether Certum's program still installs and opens on GitHub's machine, tick "check_simplysign" instead:
it uses no secrets and signs nothing.

The first signed run passed on 31 December 2026, at the first login attempt. If a later one fails, the step "Log in to SimplySign" says what the window
showed, and the run keeps a picture of the screen taken before anything was typed.

### Fallback: sign by hand, with the code from the phone

Needs a Windows computer (signing a Windows program from a Mac with this certificate is possible only with outside tools
that were not tried here).

1. Download the unsigned `Svesht-<version>-Setup.exe` from a run's file `svesht-windows` and check it against its `.sha256`.
2. Install SimplySign Desktop from Certum's support pages and log in: e-mail, then the code the phone app shows.
3. Install the Windows SDK's "Signing Tools" (it brings `signtool.exe`), then in a terminal:

   ```
   signtool sign /a /fd SHA256 /tr http://time.certum.pl /td SHA256 Svesht-<version>-Setup.exe
   signtool verify /pa /v Svesht-<version>-Setup.exe
   ```

   If more than one certificate is on the computer, name Certum's with `/sha1 <thumbprint>` in place of `/a`.
4. Make a new checksum for the signed file (`certutil -hashfile Svesht-<version>-Setup.exe SHA256`): signing changes it.

This signs the installer people download, which is what Windows checks first. The program inside it and the uninstaller
stay unsigned this way; the automatic build signs those too.
