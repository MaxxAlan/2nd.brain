' ========================================
' 2nd.brain - Silent Launcher v2.0
' Double-click to start everything hidden
' ========================================
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

projectDir = fso.GetParentFolderName(WScript.ScriptFullName)

' Ensure data dirs exist
If Not fso.FolderExists(projectDir & "\data") Then fso.CreateFolder projectDir & "\data"
If Not fso.FolderExists(projectDir & "\data\logs") Then fso.CreateFolder projectDir & "\data\logs"
If Not fso.FolderExists(projectDir & "\data\service") Then fso.CreateFolder projectDir & "\data\service"

' Start Ollama if not running
On Error Resume Next
Set http = CreateObject("MSXML2.ServerXMLHTTP")
http.Open "GET", "http://localhost:11434/api/tags", False
http.Send
ollamaRunning = (Err.Number = 0 And http.Status = 200)
On Error GoTo 0

If Not ollamaRunning Then
    WshShell.Run "ollama.exe serve", 0, False
    WScript.Sleep 3000
End If

' Start Backend using restart-backend.bat completely hidden (wait=False for concurrent startup)
WshShell.Run "cmd /c cd /d """ & projectDir & """ && restart-backend.bat", 0, False

' Start Frontend using restart-frontend.bat completely hidden (wait=False for concurrent startup)
WshShell.Run "cmd /c cd /d """ & projectDir & """ && restart-frontend.bat", 0, False

' Open local loading page in default browser
loadingUrl = "file:///" & Replace(projectDir, "\", "/") & "/data/service/loading.html"
WshShell.Run "explorer """ & loadingUrl & """"
