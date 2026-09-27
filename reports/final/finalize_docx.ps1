# Updates every field (TOC, list of figures, list of tables, page numbers) with Word, saves the .docx and exports a PDF.
param(
  [string]$Docx = "C:\Users\suhas\Major-Project\reports\SCADA_IDS_Final_Report_60pp.docx",
  [string]$Pdf  = "C:\Users\suhas\Major-Project\reports\SCADA_IDS_Final_Report_60pp.pdf"
)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
$d = $w.Documents.Open($Docx)
$d.Repaginate()
foreach ($t in $d.TablesOfContents) { $t.Update() }
foreach ($t in $d.TablesOfFigures) { $t.Update() }
$d.Fields.Update() | Out-Null
foreach ($t in $d.TablesOfContents) { $t.UpdatePageNumbers() }
foreach ($t in $d.TablesOfFigures) { $t.UpdatePageNumbers() }
$d.Repaginate()
$pages = $d.ComputeStatistics(2)
$words = $d.ComputeStatistics(0)
$d.Save()
$d.ExportAsFixedFormat($Pdf, 17)
$d.Close($false)
$w.Quit()
"pages=$pages words=$words"
