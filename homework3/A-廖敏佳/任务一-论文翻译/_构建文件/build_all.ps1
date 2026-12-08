# Build all Word deliverables of 廖敏佳's part (task 1, translation).
#
#   pwsh -File build_all.ps1                 # build the .docx files
#   pwsh -File build_all.ps1 -WithPdf        # also export the translation PDF
#
# PDF export uses Word's automation (ExportAsFixedFormat).  If Word is not
# scriptable on the machine, open the .docx and use 文件 > 导出 > 创建 PDF.
#
# The converter needs python-docx; pass -Python to point at an interpreter that
# has it (the DSH bundled runtime does).

param(
    [string]$Python = "",
    [switch]$WithPdf
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$base = Split-Path -Parent $here

if ([string]::IsNullOrWhiteSpace($Python)) {
    $candidates = @(
        "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe",
        "python"
    )
    foreach ($c in $candidates) {
        try {
            & $c -c "import docx" 2>$null
            if ($LASTEXITCODE -eq 0) { $Python = $c; break }
        }
        catch { }
    }
}
if ([string]::IsNullOrWhiteSpace($Python)) { throw "no python with python-docx found" }

$converter = Join-Path $here "md2docx.py"
$jobs = @(
    @{ md = "摘要与第1-2节第7节中文译文-廖敏佳.md"; docx = "摘要与第1-2节第7节中文译文-廖敏佳.docx" },
    @{ md = "术语对照表-全组共用-廖敏佳.md";       docx = "术语对照表-全组共用-廖敏佳.docx" },
    @{ md = "参考文献-整理-廖敏佳.md";             docx = "参考文献-整理-廖敏佳.docx" },
    @{ md = "译注与原文核对记录-廖敏佳.md";        docx = "译注与原文核对记录-廖敏佳.docx" }
)

foreach ($j in $jobs) {
    $md = Join-Path $base $j.md
    if (-not (Test-Path -LiteralPath $md)) { Write-Warning "missing: $md"; continue }
    $docx = Join-Path $base $j.docx
    & $Python $converter $md $docx
    if ($LASTEXITCODE -ne 0) { throw "conversion failed: $($j.md)" }
    Write-Output ("built: " + $j.docx)
}

if ($WithPdf) {
    $docx = Join-Path $base "摘要与第1-2节第7节中文译文-廖敏佳.docx"
    $pdf = [System.IO.Path]::ChangeExtension($docx, ".pdf")
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    try {
        $doc = $word.Documents.Open($docx, $false, $true, $false)
        $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 0, 0, 0, $true, $true,
            0, $true, $true, $false)
        $doc.Close(0)
        Write-Output ("pdf: " + $pdf)
    }
    finally {
        $word.Quit()
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
}

Write-Output "done"
