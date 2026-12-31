# PC only. Download pinned FOSD labels from the mirror and verify every MP3
# against the original publisher's SHA-256 manifest before accepting it.
param([Parameter(Mandatory)][string]$Lab)
$ErrorActionPreference = 'Stop'
$p = [Diagnostics.Process]::GetCurrentProcess()
$priority = $p.PriorityClass
$affinity = $p.ProcessorAffinity
function Get-FosdSubset {
    $Lab = (Resolve-Path -LiteralPath $Lab).Path
    $repo = Split-Path (Split-Path $PSScriptRoot)
    $relative = [IO.Path]::GetRelativePath($repo,$Lab)
    if ($relative -notmatch '^\.\.[/\\]' -and ![IO.Path]::IsPathRooted($relative)) {throw 'Private lab required'}
    $folder = Join-Path $Lab 'research-data-v7'
    [void][IO.Directory]::CreateDirectory($folder)
    if ((Get-Item $folder).LinkType) {throw 'Use a local folder'}
    $url='https://data.mendeley.com/public-api/datasets/k9sxg2twv4'
    $h=@{Accept='application/vnd.mendeley-public-dataset.1+json'}
    $meta=Invoke-RestMethod "${url}?version=4" -Headers $h
    if ($meta.doi.id -ne '10.17632/k9sxg2twv4.4' -or $meta.data_licence.short_name -ne 'CC BY 4.0' -or
        $meta.description -notmatch 'Copyright 2018 FPT Corporation' -or $meta.description -notmatch 'even commercially') {
        throw 'Changed source license'
    }
    function Write-FosdText([string]$name,[string]$content) {
        $path = Join-Path $folder $name
        if (!(Test-Path -LiteralPath $path)) {Set-Content -LiteralPath $path -Value $content -Encoding utf8}
        if ((Get-Content -LiteralPath $path -Raw).Trim().ReplaceLineEndings() -cne $content.Trim().ReplaceLineEndings()) {
            throw "Unexpected existing $name"
        }
    }
    Write-FosdText 'LICENSE-FPT.txt' $meta.description
    Write-FosdText 'ATTRIBUTION.txt' @"
Duc Chung Tran, FPT Open Speech Dataset (FOSD) - Vietnamese, version 4.
https://data.mendeley.com/datasets/k9sxg2twv4/4 (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/)
Copyright 2018 FPT Corporation. See LICENSE-FPT.txt for full permission and warranty terms.
Mirror: https://huggingface.co/datasets/doof-ferb/fpt_fosd/tree/e6ff950456eeaef7a257e79bf7f4597bb39c264c
MP3 bytes unmodified. Subset and labels from mirror. In-memory 16 kHz resampling, 10 dB noise
and label normalization during evaluation. Retain this notice with the local audio.
"@
    $index = Invoke-RestMethod "$url/files?folder_id=e9f84643-201a-45d3-8741-5955a2f67a3d&version=4" -Headers $h
    $allow = @{}
    foreach ($row in $index) { $allow[$row.content_details.sha256_hash] = $row.filename }
    if ($allow.Count -lt 250) {throw 'Incomplete official file inventory'}
    $endpoint='https://datasets-server.huggingface.co/rows?dataset=doof-ferb%2Ffpt_fosd&config=default&split=train'
    $rows = @(foreach ($offset in 0,100,200) {
        (Invoke-RestMethod "$endpoint&offset=$offset&length=100").rows | Where-Object row_idx -lt 250
    })
    if ($rows.Count -ne 250) {throw 'Incomplete selection pool'}
    $patterns = [ordered]@{
        addressTerms='\b(số nhà|địa chỉ|nhà số|số \d+|phường|quận|hẻm|ngõ)\b'
        transport='\b(đường|phố|sân bay|giao thông|tàu|xe|khoảng cách|lái)\b'
        audioVerb='\b(âm nhạc|nhạc|tắt|mở|phát)\b'
        negation='\b(không|chưa|đừng|hủy)\b'
        numberWords='\b(một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\b'
    }
    $oldManifest = Join-Path $Lab 'research-data-v6/manifest-v2.json'
    if ((Get-FileHash $oldManifest).Hash -ne 'c6d9f8f5d64619297515013238a00e4e42008aee6039adc9054109865ad60f7b') {throw 'Existing FOSD sample required'}
    $old = Get-Content $oldManifest -Raw |ConvertFrom-Json
    $rows = @($rows | Where-Object {$_.row_idx -notin $old.index -and $_.row.transcription -notin $old.reference})
    $used=@{}
    $manifest = @(foreach ($group in $patterns.Keys) {
        $chosen=@($rows | Where-Object {!$used.ContainsKey([int]$_.row_idx) -and $_.row.transcription -match $patterns[$group]} | Select-Object -First 8)
        foreach ($r in $chosen) {
            $i = [int]$r.row_idx
            $used[$i]=$true
            $uri = [uri]$r.row.audio[0].src
            $expected="/cached-assets/doof-ferb/fpt_fosd/--/e6ff950456eeaef7a257e79bf7f4597bb39c264c/--/default/train/$i/audio/audio.mp3"
            if ($uri.Scheme -ne 'https' -or $uri.Host -ne 'datasets-server.huggingface.co' -or $uri.AbsolutePath -cne $expected) {throw 'Unexpected mirror revision'}
            $file="$folder/clip-$i.mp3"
            if (!(Test-Path -LiteralPath $file)) {
                $body=(Invoke-WebRequest $uri -MaximumRetryCount 2).Content
                if ($body.Length -gt 500000 -or $body -isnot [byte[]]) {throw 'Unexpected response'}
                $hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($body)).ToLowerInvariant()
                if (!$allow.ContainsKey($hash) -or $hash -in $old.sha256) {throw "Unverified source MP3 at $i"}
                [IO.File]::WriteAllBytes($file,$body)
            }
            $hash=(Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant()
            if (!$allow.ContainsKey($hash) -or $hash -in $old.sha256) {throw "Changed MP3 at $i"}
            [pscustomobject]@{index=$i;group=$group;sha256=$hash;source=$allow[$hash];reference=$r.row.transcription}
        }
    })
    if (($manifest.sha256 | Sort-Object -Unique).Count -ne $manifest.Count) {throw 'Duplicate MP3'}
    Write-FosdText 'manifest-v7.json' ($manifest | ConvertTo-Json -Depth 3 -Compress)
    $manifest|Group-Object group|Select-Object Name,Count
    $digest = (Get-FileHash "$folder/manifest-v7.json").Hash
    if ($digest -ne 'ee3e72834ed8de42bd2b530eb0a44bd24dd1d04ae670a5508ea1afbd930fef6f') {
        throw 'Unexpected label or MP3 list'
    }
    Write-Output $digest
}
try {
    $p.PriorityClass = 'Idle'
    $p.ProcessorAffinity = [IntPtr]4
    Get-FosdSubset
} finally {
    $p.ProcessorAffinity = $affinity
    $p.PriorityClass = $priority
}


