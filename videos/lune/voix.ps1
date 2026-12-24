# Voix off avec la voix Windows « Paul », hors ligne et gratuite. Écrit un .wav par phrase et le moment de chaque mot.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.DataReader,Windows.Storage.Streams,ContentType=WindowsRuntime]
$as = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | select -First 1
function Wait-Op($op, $type) { $t = $as.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
$lines = @(
 "Et si, ce soir, la Lune disparaissait ?",
 "D'abord, les nuits deviennent beaucoup plus sombres. Et on voit bien mieux les étoiles.",
 "Les marées ne s'arrêtent pas, mais elles sont bien plus faibles : il ne reste que l'effet du Soleil.",
 "Les animaux qui se repèrent à la lumière de la Lune sont perdus.",
 "Et sur des millions d'années, l'axe de la Terre pourrait pencher beaucoup plus, et bouleverser les saisons.",
 "Et vous, qu'est-ce qui vous manquerait en premier ?")
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$s.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ? DisplayName -eq 'Microsoft Paul'
$s.Options.SpeakingRate = 1.08
$s.Options.IncludeWordBoundaryMetadata = $true
$out = @()
for ($i = 0; $i -lt $lines.Count; $i++) {
  $st = Wait-Op ($s.SynthesizeTextToStreamAsync($lines[$i])) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $r = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
  [void](Wait-Op ($r.LoadAsync([uint32]$st.Size)) ([uint32]))
  $b = New-Object byte[] $st.Size; $r.ReadBytes($b)
  [IO.File]::WriteAllBytes("$PSScriptRoot\v$i.wav", $b)
  $w = @(); foreach ($tr in $st.TimedMetadataTracks) { foreach ($c in $tr.Cues) { if ($c.Text) { $w += @{ t = $c.StartTime.TotalSeconds; w = $c.Text; p = $c.StartPositionInInput } } } }
  $out += @{ text = $lines[$i]; words = $w }
}
[IO.File]::WriteAllText("$PSScriptRoot\mots.json", (ConvertTo-Json $out -Depth 5))
