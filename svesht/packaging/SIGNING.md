# Signing Свещ's installers

Signing is off until the keys exist, and then happens only in a run the owner starts by hand with "sign" ticked (GitHub,
Actions, "Свещ installers", Run workflow). A push never signs. Keys are never committed, pasted into a chat or mailed.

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

While the repository is private, the only routes open are the 209 EUR certificate or waiting. Proposed: sign the Mac build first, and take Certum's Open Source certificate for Windows once the repository is public.

A new certificate does not silence SmartScreen at once: the blue window then names the publisher, and it stops appearing as
downloads build the certificate's reputation.

`build_windows.sh` signs when it is given `SIGNTOOL` and `SVESHT_SIGN_THUMBPRINT` (the certificate's thumbprint, with the
certificate in the Windows certificate store): `Svesht.exe`, the speech recogniser, the uninstaller and `Setup.exe`. How the
certificate reaches GitHub's machine depends on the issuer (Certum's cloud needs a sign-in step), so that step is added to
the workflow once a certificate exists. Its secrets go into the same `signing` environment and only to the signing step.
