# Narra o roteiro com a voz Daniel (pt-BR) do Windows, uma frase por arquivo.
param([string]$Roteiro,[string]$Saida)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.DataReader,Windows.Storage.Streams,ContentType=WindowsRuntime]
$gen=[System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'}|Select-Object -First 1
function Wait-Op($op,$tipo){$t=$gen.MakeGenericMethod($tipo).Invoke($null,@($op));$t.Wait();$t.Result}
$s=New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$s.Voice=[Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices|Where-Object{$_.DisplayName -match 'Daniel'}|Select-Object -First 1
$s.Options.SpeakingRate=1.08
New-Item -ItemType Directory -Force $Saida|Out-Null
$r=[IO.File]::ReadAllText($Roteiro,[Text.Encoding]::UTF8)|ConvertFrom-Json
foreach($c in $r){$i=0;foreach($f in $c.falas){$f=@($f);$txt=$f[$f.Count-1]
 $st=Wait-Op $s.SynthesizeTextToStreamAsync($txt) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
 $d=New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0));[void](Wait-Op $d.LoadAsync([uint32]$st.Size) ([uint32]))
 $b=New-Object byte[] $st.Size;$d.ReadBytes($b);[IO.File]::WriteAllBytes("$Saida\$($c.id)_$i.wav",$b);$i++}}
