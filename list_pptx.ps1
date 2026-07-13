Get-ChildItem -Recurse "D:\\IT-place\\FPT\\KY_3\\MAS291-Statistics & Probability" -File -Filter "*.pptx" | Select-Object Name, Length | Sort-Object Length -Descending | Select-Object -First 10
