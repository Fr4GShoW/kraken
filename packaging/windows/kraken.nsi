; ===========================================================================
;  Kraken AI - Windows setup program (NSIS)
;
;  Build:   makensis -DVERSION=4.6.1 -DSRC=<staged dir> -DOUTFILE=<out.exe> kraken.nsi
;           (packaging/windows/build-exe.sh does all of that)
;
;  Per-user install, no administrator rights:
;    %LOCALAPPDATA%\Programs\KrakenAI
;  The setup copies Kraken, then runs install.ps1, which installs Python 3.12
;  if needed, creates the environment, connects the AI tools, adds the Start
;  menu / desktop shortcuts and the sign-in autostart.
;  Silent install:  KrakenAI-Setup.exe /S
; ===========================================================================

Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"
!include "x64.nsh"

!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef SRC
  !error "pass -DSRC=<staged directory>"
!endif
!ifndef OUTFILE
  !define OUTFILE "KrakenAI-Setup-${VERSION}.exe"
!endif

!define APPNAME "Kraken AI"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\KrakenAI"
!define PROJECT_URL "https://github.com/Fr4GShoW/kraken"

Name "${APPNAME}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\KrakenAI"
InstallDirRegKey HKCU "Software\KrakenAI" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
BrandingText "Kraken AI ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "${APPNAME} Setup"
VIAddVersionKey "CompanyName" "Fr4GShoW"
VIAddVersionKey "LegalCopyright" "MIT License"

!define MUI_ICON "${SRC}/kraken/assets/kraken.ico"
!define MUI_UNICON "${SRC}/kraken/assets/kraken.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Welcome to Kraken AI"
!define MUI_WELCOMEPAGE_TEXT "Kraken AI plugs 120+ security tools into the AI tools you already use (Claude Code, Claude Desktop, Cursor, Windsurf, VS Code Copilot, Gemini CLI, Codex CLI, OpenCode) through the Model Context Protocol.$\r$\n$\r$\nSetup installs everything for your user only - no administrator rights needed. If Python 3.12 is missing it is installed automatically.$\r$\n$\r$\nAn internet connection is required."
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Open Kraken AI"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_LINK "Project page and help"
!define MUI_FINISHPAGE_LINK_LOCATION "${PROJECT_URL}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${SRC}/LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var PS

Function .onInit
  ${If} ${RunningX64}
    ; NSIS is 32-bit: use the native 64-bit PowerShell, not the WOW64 one
    StrCpy $PS "$WINDIR\sysnative\WindowsPowerShell\v1.0\powershell.exe"
  ${Else}
    StrCpy $PS "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
  ${EndIf}
FunctionEnd

Function un.onInit
  StrCpy $PS "powershell.exe"
FunctionEnd

Section "Kraken AI (required)" SecCore
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${SRC}/*"
  WriteRegStr HKCU "Software\KrakenAI" "InstallDir" "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "Fr4GShoW"
  WriteRegStr HKCU "${UNINST_KEY}" "URLInfoAbout" "${PROJECT_URL}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\kraken\assets\kraken.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
SectionEnd

Section "Connect my AI tools" SecClients
SectionEnd

Section "Start Kraken when I sign in" SecAuto
SectionEnd

Section /o "Install security tools (nmap, nuclei, ffuf, sqlmap, ...)" SecTools
SectionEnd

; Runs last: one call to install.ps1 with the options chosen above.
Section "-Setup"
  StrCpy $0 "-Yes"
  ${IfNot} ${SectionIsSelected} ${SecClients}
    StrCpy $0 "$0 -NoClients"
  ${EndIf}
  ${IfNot} ${SectionIsSelected} ${SecAuto}
    StrCpy $0 "$0 -NoAutostart"
  ${EndIf}
  ${If} ${SectionIsSelected} ${SecTools}
    StrCpy $0 "$0 -Tools"
  ${EndIf}
  DetailPrint "Setting up Kraken (Python, packages, AI tools) - a console window shows progress..."
  ExecWait '"$PS" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\install.ps1" $0' $1
  ${If} $1 != 0
    DetailPrint "Setup finished with errors (code $1)."
    MessageBox MB_ICONEXCLAMATION|MB_OK "Kraken was copied, but the setup step reported a problem (code $1).$\r$\n$\r$\nOpen Kraken AI and press 'Set up Kraken now', or run install.bat in:$\r$\n$INSTDIR" /SD IDOK
  ${Else}
    DetailPrint "Kraken AI is ready."
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecCore} "Kraken AI, its MCP server and the control panel."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecClients} "Register Kraken as an MCP server in every AI tool found on this PC."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecAuto} "Start the Kraken server automatically when you sign in to Windows."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecTools} "Download the security tools that exist for Windows (winget, official GitHub releases, pip). Takes a while."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function LaunchApp
  ${If} ${FileExists} "$SMPROGRAMS\Kraken AI.lnk"
    ExecShell "" "$SMPROGRAMS\Kraken AI.lnk"
  ${Else}
    ExecShell "" "$INSTDIR\bin\kraken.cmd" "gui" SW_HIDE
  ${EndIf}
FunctionEnd

Section "Uninstall"
  DetailPrint "Removing autostart, AI-client registrations and shortcuts..."
  ${If} ${FileExists} "$INSTDIR\bin\kraken.cmd"
    nsExec::ExecToLog '"$INSTDIR\bin\kraken.cmd" uninstall --yes'
  ${EndIf}
  Delete "$SMPROGRAMS\Kraken AI.lnk"
  Delete "$DESKTOP\Kraken AI.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "Software\KrakenAI"
SectionEnd
