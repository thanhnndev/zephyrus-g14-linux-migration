# Mute/unmute, set volume or show the state of the default speaker. Usage: .\mute.ps1 on|off|status|vol [-Level 0-100]
param([ValidateSet('on','off','status','vol')][string]$Action = 'status', [int]$Level = -1)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {
  int f(); int g(); int h(); int i();
  int SetMasterVolumeLevelScalar(float level, Guid ctx);
  int j(); int GetMasterVolumeLevelScalar(out float level);
  int k(); int l(); int m(); int n();
  int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, Guid ctx);
  int GetMute(out bool mute);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref Guid id, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int f(); int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice d); }
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
public static class Vol {
  static IAudioEndpointVolume Ep() {
    var e = (IMMDeviceEnumerator)(new MMDeviceEnumerator());
    IMMDevice d; e.GetDefaultAudioEndpoint(0, 1, out d);
    Guid iid = typeof(IAudioEndpointVolume).GUID; object o;
    d.Activate(ref iid, 23, IntPtr.Zero, out o); return (IAudioEndpointVolume)o;
  }
  public static void SetMute(bool m) { Ep().SetMute(m, Guid.Empty); }
  public static void SetVol(float v) { Ep().SetMasterVolumeLevelScalar(v, Guid.Empty); }
  public static bool GetMute() { bool m; Ep().GetMute(out m); return m; }
  public static float GetVol() { float v; Ep().GetMasterVolumeLevelScalar(out v); return v; }
}
"@
if ($Action -eq 'on')  { [Vol]::SetMute($true) }
if ($Action -eq 'off') { [Vol]::SetMute($false) }
if ($Action -eq 'vol' -and $Level -ge 0) { [Vol]::SetVol($Level / 100.0) }
"mute=$([Vol]::GetMute()) volume=$([math]::Round([Vol]::GetVol()*100))%"
