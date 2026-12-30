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

//! Before a world is torn down (Play stopping in the Workbench, a mission ending in the game), while its entities still
//! exist: our components forget the pieces they listed. Without it the lists kept the dead play world's pieces and the
//! next tunnel piece deleted (Rebuild TT) or the next Play crashed the Workbench (found 2026-12-22)
modded class ArmaReforgerScripted
{
	override protected void OnBeforeWorldCleanup()
	{
		GZ_TunnelExposureComponent.ForgetWorld();
		GZ_UndergroundFogComponent.ForgetWorld();
		GZ_PowerGrid.ForgetWorld();
		GZ_ClotheslineRegistry.ForgetWorld();
		GZ_WallVariantComponent.ForgetWorld();
		GZ_FallenDoorFall.ForgetWorld();
		GZ_NuttyPuttyTrapComponent.ForgetWorld(false);
		GZ_SceneCost.ForgetWorld(false);
		super.OnBeforeWorldCleanup();
	}

	override void OnGameEnd()
	{
		GZ_TunnelExposureComponent.ForgetWorld();
		GZ_UndergroundFogComponent.ForgetWorld();
		GZ_PowerGrid.ForgetWorld();
		GZ_ClotheslineRegistry.ForgetWorld();
		GZ_WallVariantComponent.ForgetWorld();
		GZ_FallenDoorFall.ForgetWorld();
		GZ_NuttyPuttyTrapComponent.ForgetWorld(false);
		GZ_SceneCost.ForgetWorld(false);
		super.OnGameEnd();
	}
}
