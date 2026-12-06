#ifdef WORKBENCH
//! The tunnel build tool draws markers, a preview piece and a key strip into the editor's world, and pressing Play left them
//! standing. The game says here that play is starting, so the tool can take them away.
class GZ_TunnelPlayHook
{
	static ref ScriptInvoker s_OnPlay = new ScriptInvoker();
}

modded class ArmaReforgerScripted
{
	override bool OnGameStart()
	{
		GZ_TunnelPlayHook.s_OnPlay.Invoke();
		return super.OnGameStart();
	}
}
#endif
