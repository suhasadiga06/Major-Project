param([string]$Name="SCADA_IDS_Open_Day_Banner")
$d=$PSScriptRoot
$pp=New-Object -ComObject PowerPoint.Application
$p=$pp.Presentations.Open("$d\$Name.pptx",$true,$false,$false)
$p.Slides(1).Export("$d\$Name`_preview.png","PNG",2700,1800)
$p.Slides(1).Export("$d\$Name`_print.png","PNG",10800,7200)
$p.SaveAs("$d\$Name.pdf",32)
$p.Close(); $pp.Quit()
