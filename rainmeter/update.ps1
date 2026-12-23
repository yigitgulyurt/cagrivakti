$ErrorActionPreference = 'Stop';
Add-Type -AssemblyName System.Windows.Forms;
$site = 'https://cagrivakti.com.tr';
$file = $null;
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;
    $r = Invoke-RestMethod -Uri ($site + '/api/rainmeter-release.json') -TimeoutSec 12 -MaximumRedirection 0;
    if ([int]$r.code -le $installed) {
        [void][Windows.Forms.MessageBox]::Show('En güncel sürümü kullanıyorsunuz.', 'Çağrı Vakti');
        return;
    }
    if ($r.version -notmatch '^[0-9]+\.[0-9]+$' -or $r.sha256 -notmatch '^[a-f0-9]{64}$') { throw 'metadata' }
    $name = 'CagriVakti-Rainmeter-' + $r.version + '.rmskin';
    $file = Join-Path ([IO.Path]::GetTempPath()) ('CagriVakti-' + [guid]::NewGuid().ToString('N') + '.rmskin');
    Invoke-WebRequest -UseBasicParsing -Uri ($site + '/download-widget/' + $name) -OutFile $file -TimeoutSec 45 -MaximumRedirection 0;
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $r.sha256) { throw 'checksum' }
    Start-Process -FilePath $file -Wait;
} catch {
    [void][Windows.Forms.MessageBox]::Show('Güncelleme tamamlanamadı. Tekrar deneyin veya cagrivakti.com.tr/indir adresini kullanın.', 'Çağrı Vakti');
} finally {
    if ($file -and (Test-Path -LiteralPath $file)) { Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue }
}
