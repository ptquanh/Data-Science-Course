param(
    [Parameter(Mandatory = $true)][string]$PptxPath,
    [Parameter(Mandatory = $true)][string]$PlacementsJson,
    [Parameter(Mandatory = $true)][string]$AnimationsJson,
    [Parameter(Mandatory = $true)][string]$PreviewDir
)

$ErrorActionPreference = "Stop"

$msoFalse = 0
$msoTrue = -1
$PT_PER_IN = 72.0

$placements = Get-Content -Path $PlacementsJson -Raw -Encoding UTF8 | ConvertFrom-Json
$animations = Get-Content -Path $AnimationsJson -Raw -Encoding UTF8 | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path $PreviewDir | Out-Null

$pp = $null
$pres = $null
try {
    $pp = New-Object -ComObject PowerPoint.Application
    $pres = $pp.Presentations.Open($PptxPath, $msoFalse, $msoFalse, $msoFalse)

    # 1. Embed GIF, PNG, and native SVG Graphics in exact array order
    foreach ($item in $placements) {
        $slide = $pres.Slides.Item([int]$item.slide_num)
        $leftPt   = [single]([double]$item.left_in * $PT_PER_IN)
        $topPt    = [single]([double]$item.top_in * $PT_PER_IN)
        $widthPt  = [single]([double]$item.width_in * $PT_PER_IN)
        $heightPt = [single]([double]$item.height_in * $PT_PER_IN)

        $shp = $slide.Shapes.AddPicture($item.svg, $msoFalse, $msoTrue, $leftPt, $topPt, $widthPt, $heightPt)
        $shp.Name = [string]$item.name
        if ($item.behind_content) {
            $shp.ZOrder(1)
        }
    }

    # 2. Bring designated foreground callouts / badges to front cleanly (do NOT disturb Slide 9 diorama 1..4 stack!)
    foreach ($sIdx in @(3, 4, 5, 6, 7, 9, 10)) {
        $sObj = $pres.Slides.Item($sIdx)
        $toFront = @()
        foreach ($shp in $sObj.Shapes) {
            if ($shp.Name -match '^s3_callout_|^s4_map_|^s5_callout_|^s6_globe_cue_|^\!\!cin_warsaw_highlight$|^\!\!dev_') {
                $toFront += $shp
            }
        }
        foreach ($shp in $toFront) {
            try { $shp.ZOrder(0) } catch {}
        }
    }
    foreach ($pair in @(@(3, 's3_callout_txt'), @(5, 's5_callout_txt'))) {
        try { $pres.Slides.Item([int]$pair[0]).Shapes.Item([string]$pair[1]).ZOrder(0) } catch {}
    }
    foreach ($name in @('s7_diagram_background', 's7_cell_tilt', '!!cin_cell_focus', 's7_title', 's7_dim_bot_txt')) {
        $pres.Slides.Item(7).Shapes.Item($name).ZOrder(0)
    }

    # 3. Apply PowerPoint MainSequence Animations (with optional deceleration & direction)
    foreach ($anim in $animations) {
        $slide = $pres.Slides.Item([int]$anim.slide_num)
        $shp = $slide.Shapes.Item([string]$anim.shape_name)
        $eff = $slide.TimeLine.MainSequence.AddEffect($shp, [int]$anim.effect, 0, [int]$anim.trigger)
        if ($anim.exit) {
            $eff.Exit = $msoTrue
        }
        $eff.Timing.Duration = [single]$anim.duration
        if ($null -ne $anim.delay -and [double]$anim.delay -gt 0.0) {
            $eff.Timing.TriggerDelayTime = [single]$anim.delay
        }
        if ($null -ne $anim.decelerate -and [double]$anim.decelerate -gt 0.0) {
            try { $eff.Timing.Decelerate = [single]$anim.decelerate } catch {}
        }
        if ($null -ne $anim.direction) {
            try { $eff.EffectParameters.Direction = [int]$anim.direction } catch {}
        }
    }

    # 4. Report Morph + Animation status on Slides 3..10
    foreach ($sIdx in @(3, 4, 5, 6, 7, 8, 9, 10)) {
        $slide = $pres.Slides.Item($sIdx)
        $tr = $slide.SlideShowTransition
        $cnt = $slide.TimeLine.MainSequence.Count
        Write-Host ("Slide {0}: EntryEffect={1}, MorphDur={2}, AnimCount={3}" -f $sIdx, $tr.EntryEffect, $tr.Duration, $cnt)
    }

    # 5. Save updated PPTX
    $pres.Save()

    # 6. Export preview PNGs for all slides (1..N)
    foreach ($sIdx in 1..$pres.Slides.Count) {
        $slide = $pres.Slides.Item($sIdx)
        $pngPath = Join-Path $PreviewDir ("slide_{0:D2}.png" -f $sIdx)
        $slide.Export($pngPath, "PNG", 1920, 1080)
    }

    Write-Host ("Embedded {0} media items and {1} PowerPoint animations; exported PNG previews to {2}" -f $placements.Count, $animations.Count, $PreviewDir)
}
finally {
    if ($pres -ne $null) {
        try { $pres.Close() } catch {}
    }
    if ($pp -ne $null) {
        try {
            if ($pp.Presentations.Count -eq 0) {
                $pp.Quit()
            }
        } catch {}
    }
}
