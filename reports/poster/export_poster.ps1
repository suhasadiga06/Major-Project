$d=$PSScriptRoot
$pp=New-Object -ComObject PowerPoint.Application
$p=$pp.Presentations.Open("$d\SCADA_IDS_Poster_A4.pptx",$true,$false,$false)
$p.Slides(1).Export("$d\SCADA_IDS_Poster_A4.png","PNG",2481,3507)
$p.SaveAs("$d\SCADA_IDS_Poster_A4.pdf",32)
$p.Close(); $pp.Quit()
