' ========================================
' 2nd.brain - Silent Launcher v2.0
' Double-click to start everything hidden
' ========================================
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

projectDir = fso.GetParentFolderName(WScript.ScriptFullName)
backendDir = projectDir & "\backend"
frontendDir = projectDir & "\frontend"
venvPython = projectDir & "\backend\venv\Scripts\python.exe"

' Ensure data dirs exist
If Not fso.FolderExists(projectDir & "\data") Then fso.CreateFolder projectDir & "\data"
If Not fso.FolderExists(projectDir & "\data\logs") Then fso.CreateFolder projectDir & "\data\logs"

' Kill old instances
WshShell.Run "taskkill /fi ""WINDOWTITLE eq 2nd.brain Backend*"" /f", 0, True
WshShell.Run "taskkill /fi ""WINDOWTITLE eq 2nd.brain Frontend*"" /f", 0, True
WScript.Sleep 1000

' Check if backend is already running
isRunning = False
On Error Resume Next
Set http = CreateObject("MSXML2.ServerXMLHTTP")
http.Open "GET", "http://127.0.0.1:8000/", False
http.Send
If Err.Number = 0 And http.Status = 200 Then isRunning = True
On Error GoTo 0

If isRunning Then
    WshShell.Run "http://localhost:2406"
    WScript.Quit
End If

' Start Ollama if not running
On Error Resume Next
Set http2 = CreateObject("MSXML2.ServerXMLHTTP")
http2.Open "GET", "http://localhost:11434/api/tags", False
http2.Send
ollamaRunning = (Err.Number = 0 And http2.Status = 200)
On Error GoTo 0

If Not ollamaRunning Then
    WshShell.Run "ollama.exe serve", 0, False
    WScript.Sleep 5000
End If

' Start Backend (visible window for debugging)
WshShell.Run "cmd /c cd /d """ & backendDir & """ && title 2nd.brain Backend && """ & venvPython & """ run.py", 0, False

' Wait for backend ready (max 30s)
ready = False
For i = 1 To 30
    WScript.Sleep 1000
    On Error Resume Next
    Set http3 = CreateObject("MSXML2.ServerXMLHTTP")
    http3.Open "GET", "http://127.0.0.1:8000/", False
    http3.Send
    If Err.Number = 0 And http3.Status = 200 Then ready = True: Exit For
    On Error GoTo 0
Next

If Not ready Then
    MsgBox "Backend failed to start in 30 seconds.", 48, "2nd.brain"
    WScript.Quit
End If

' Start Frontend
WshShell.Run "cmd /c cd /d """ & frontendDir & """ && title 2nd.brain Frontend && npm run dev", 0, False

WScript.Sleep 4000
WshShell.Run "http://localhost:2406"
