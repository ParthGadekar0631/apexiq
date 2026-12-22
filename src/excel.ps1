# Recalculate this generated file in a private Excel instance. No edits are saved.
param([string]$Path)
$ErrorActionPreference = 'Stop'
$excel = New-Object -ComObject Excel.Application
try {
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Open($Path,0,$true)
    $excel.CalculateFullRebuild()
    $audit = $book.Worksheets.Item('Audit')
    $checks = $audit.Range('F8:F61').Value2
    foreach ($result in $checks) {
        if ($result -ne 'PASS') { throw "Excel comparison failed $result" }
    }
    if ($checks.Length -ne 54) { throw 'Incomplete comparison' }
    foreach ($sheet in $book.Worksheets) {
        $area = $sheet.UsedRange.Address()
        if ($sheet.Evaluate("SUMPRODUCT(--ISERROR($area))") -ne 0) {
            throw "Formula error on $($sheet.Name)"
        }
    }
    $stops = $book.Worksheets.Item('Stops')
    $metrics = $book.Worksheets.Item('Metrics')
    $lane = $metrics.Range('B19').Value2
    $stops.Range('F6').ClearContents() | Out-Null
    $excel.CalculateFull()
    if ($metrics.Range('B16').Value2 -ne 20 -or $metrics.Range('B19').Value2 -ne $lane) {
        throw 'Missing stationary time changed lane duration or usable count is incorrect'
    }
    $stops.Range('F6').Value2 = 10.0
    $excel.CalculateFull()
    if ($audit.Range('F22').Value2 -ne 'FAIL') { throw 'Edited stop did not trigger a discrepancy' }
    Write-Output "Microsoft Excel $($excel.Version) build $($excel.Build), 54 checks and change detection verified"
}
finally {
    if ($book) { $book.Close($false) }
    $excel.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
