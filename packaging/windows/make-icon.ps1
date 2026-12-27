using namespace System.Drawing
using namespace System.Drawing.Drawing2D

# Build-time only. Works with Windows PowerShell 5.1 and PowerShell 7 on Windows.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputPath)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing
if (-not [IO.Path]::IsPathRooted($OutputPath) -or [IO.Path]::GetExtension($OutputPath) -ne '.ico') {
    throw 'Pass an absolute .ico filename to -OutputPath.'
}

$source = Join-Path $PSScriptRoot '..\..\src\unimm'
$js = Get-Content -LiteralPath (Join-Path $source 'board.js') -Raw -Encoding UTF8
$css = Get-Content -LiteralPath (Join-Path $source 'board.css') -Raw -Encoding UTF8
$logo = [regex]::Match($js, '(?s)function logo\(\)\s*\{.*?return mark;').Value
$style = [regex]::Match($css, '\.brandmark\s*\{[^}]+\}').Value
$strokes = [regex]::Matches($logo, '\["([^"]+)",\s*"(#[a-fA-F0-9]{6})"\]')

# Absolute vertices of the board's three paths. Fail on geometry changes rather
# than silently shipping an obsolete mark. Read the palette from the board.
if ($logo -notmatch 'viewBox:\s*"0 0 40 40"' -or $strokes.Count -ne 3 -or
    $strokes[0].Groups[1].Value -cne 'M4 8v17l9 6 16-10V9' -or
    $strokes[1].Groups[1].Value -cne 'M11 9v12l16 10 9-6V8' -or
    $strokes[2].Groups[1].Value -cne 'M4 8l9-5 14 9 9-4M4 8l9 5 14-10 9 5' -or
    $style -notmatch 'fill:\s*none;' -or $style -notmatch 'stroke-width:\s*3\.2;' -or
    $style -notmatch 'stroke-linecap:\s*round;' -or $style -notmatch 'stroke-linejoin:\s*round;') {
    throw 'Board geometry changed. Update and review the Windows icon.'
}
$lines = @(
    @(0, 4,8, 4,25, 13,31, 29,21, 29,9),
    @(1, 11,9, 11,21, 27,31, 36,25, 36,8),
    @(2, 4,8, 13,3, 27,12, 36,8),
    @(2, 4,8, 13,13, 27,3, 36,8)
)
$rail = [regex]::Match($css, '--rail:\s*(#[a-fA-F0-9]{6});')
if (-not $rail.Success) { throw 'Missing board background color.' }

function New-UniMMIconFrame([int]$Size) {
    # Supersample the vector paths so small taskbar sizes stay legible.
    $large = [Bitmap]::new($Size * 4, $Size * 4)
    $frame = [Bitmap]::new($Size, $Size)
    $g = [Graphics]::FromImage($large)
    $out = [Graphics]::FromImage($frame)
    $tile = [GraphicsPath]::new()
    $brush = [SolidBrush]::new([ColorTranslator]::FromHtml($rail.Groups[1].Value))
    $stream = [IO.MemoryStream]::new()
    try {
        $g.SmoothingMode = [SmoothingMode]::AntiAlias
        $g.PixelOffsetMode = [PixelOffsetMode]::Half
        $g.ScaleTransform($large.Width / 40.0, $large.Height / 40.0)
        $tile.AddArc(0, 0, 16, 16, 180, 90)
        $tile.AddArc(24, 0, 16, 16, 270, 90)
        $tile.AddArc(24, 24, 16, 16, 0, 90)
        $tile.AddArc(0, 24, 16, 16, 90, 90)
        $tile.CloseFigure()
        $g.FillPath($brush, $tile)
        # The board aligns the mark to text. Center the same strokes (y=3..31)
        # on the standalone square tile, without changing the geometry.
        $g.TranslateTransform(0, 3)
        foreach ($line in $lines) {
            $color = [ColorTranslator]::FromHtml($strokes[$line[0]].Groups[2].Value)
            $pen = [Pen]::new($color, 3.2)
            try {
                $pen.StartCap = $pen.EndCap = [LineCap]::Round
                $pen.LineJoin = [LineJoin]::Round
                [PointF[]]$points = for ($i = 1; $i -lt $line.Length; $i += 2) {
                    [PointF]::new($line[$i], $line[$i + 1])
                }
                $g.DrawLines($pen, $points)
            } finally { $pen.Dispose() }
        }
        $out.InterpolationMode = [InterpolationMode]::HighQualityBicubic
        $out.PixelOffsetMode = [PixelOffsetMode]::Half
        $out.DrawImage($large, 0, 0, $Size, $Size)
        $frame.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
        return ,$stream.ToArray()
    } finally {
        $stream.Dispose()
        $brush.Dispose()
        $tile.Dispose()
        $out.Dispose()
        $g.Dispose()
        $frame.Dispose()
        $large.Dispose()
    }
}

# ICONDIR and seven 16-byte ICONDIRENTRY records, then their 32-bit PNG data.
$sizes = 16, 24, 32, 48, 64, 128, 256
$memory = [IO.MemoryStream]::new()
$writer = [IO.BinaryWriter]::new($memory)
try {
    $writer.Write([uint16]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]$sizes.Length)
    $offset = 6 + 16 * $sizes.Length
    foreach ($size in $sizes) {
        $frameBytes = New-UniMMIconFrame $size
        $dimension = $size % 256 # zero denotes 256 pixels
        $writer.Write([byte[]]@($dimension, $dimension, 0, 0))
        $writer.Write([uint16]1)
        $writer.Write([uint16]32)
        $writer.Write([uint32]$frameBytes.Length)
        $writer.Write([uint32]$offset)
        $directoryPosition = $memory.Position
        $memory.Position = $offset
        $writer.Write([byte[]]$frameBytes)
        $offset = $memory.Position
        $memory.Position = $directoryPosition
    }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($OutputPath))
    [IO.File]::WriteAllBytes($OutputPath, $memory.ToArray())
} finally {
    $writer.Dispose()
    $memory.Dispose()
}
