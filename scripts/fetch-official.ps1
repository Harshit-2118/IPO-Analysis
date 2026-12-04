param(
    [Parameter(Mandatory=$true)][string]$Url,
    [Parameter(Mandatory=$true)][string]$Output,
    [Parameter(Mandatory=$true)][string]$Metadata
)
$ErrorActionPreference='Stop'
$uri=[Uri]$Url
$allowed=@('www.nseindia.com','www.nseindia.in','nsearchives.nseindia.com','nsearchives.nseindia.in')
if ($uri.Scheme -ne 'https' -or $uri.Host -notin $allowed -or $uri.UserInfo) { throw 'Unsupported official source' }
# Standard .NET HTTP transport. No cookies, credential forwarding or proxy rotation.
$response=Invoke-WebRequest -Uri $uri -OutFile $Output -PassThru -TimeoutSec 40 -MaximumRedirection 0
if ((Get-Item -LiteralPath $Output).Length -gt 40000000) { throw 'Source exceeds size limit' }
$headers=@{}
foreach ($key in $response.Headers.Keys) { $headers[$key]=($response.Headers[$key] -join ', ') }
$headers['IPO-Atlas-Transport']='powershell-net-http'
$headers | ConvertTo-Json -Compress | Set-Content -LiteralPath $Metadata -Encoding utf8
