//! Is this entity part of a running game? GetGame().InPlayMode() alone is not enough: in the Workbench it stays true after
//! Play has stopped (measured 2026-12-22), so every entity spawned in the World Editor afterwards (the snap tool's pieces,
//! the catalog rebuild's test spawns) ran our play-mode code, and deleting such a tunnel piece crashed the Workbench.
//! BaseWorld.IsEditMode() does not tell either: after a Play session the editor's world answers false as well (measured
//! 2026-12-22). What does tell: an entity of the running game lives in the game's world; an editor entity does not.
//!
//! The play world is also remembered here. When Play stops, the Workbench frees that world's entities without OnDelete and
//! without the game's OnBeforeWorldCleanup / OnGameEnd, but our call queue keeps running. Check() notices that the game
//! no longer plays that world and empties every static list then, without touching the old entities. The ticks ask Gone()
//! first as well, for the time until the next Check().
class GZ_Play
{
	protected static BaseWorld s_World;					// the play world our lists belong to; compared only, never used
	protected static ArmaReforgerScripted s_WatchGame;	// the game whose call queue runs Check()
	protected static int s_iOtherWorldLogged;

	//------------------------------------------------------------------------------------------------
	static bool In(IEntity owner)
	{
		ArmaReforgerScripted game = GetGame();
		if (!game || !game.InPlayMode())
			return false;

		if (!owner)
			return true;

		BaseWorld world = owner.GetWorld();
		if (!world || world.IsEditMode())
			return false;

		BaseWorld gameWorld = game.GetWorld();
		if (gameWorld && gameWorld != world)
		{
			if (s_iOtherWorldLogged < 3)
			{
				s_iOtherWorldLogged++;
				Print("GZ_Play: an entity outside the game's world (World Editor after a Play session): play-mode code skipped for it");
			}

			return false;
		}

		Watch(game, world);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! True when the lists hold pieces of a world the game no longer plays
	static bool Gone()
	{
		if (!s_World)
			return false;

		ArmaReforgerScripted game = GetGame();
		return !game || !game.InPlayMode() || game.GetWorld() != s_World;
	}

	//------------------------------------------------------------------------------------------------
	protected static void Watch(ArmaReforgerScripted game, BaseWorld world)
	{
		if (world != s_World)
		{
			if (s_World)
				Forget("a new play world started while the old one's lists were still full");

			s_World = world;
		}

		if (game == s_WatchGame)
			return;

		s_WatchGame = game;
		game.GetCallqueue().CallLater(Check, 250, true);
		GZ_CaveEar.Start(game);
	}

	//------------------------------------------------------------------------------------------------
	protected static void Check()
	{
		if (Gone())
			Forget("the play world is gone (Play stopped)");
	}

	//------------------------------------------------------------------------------------------------
	//! Empties every play-world static list across our scripts. The old world's entities may already be freed: nothing here touches them
	static void Forget(string why)
	{
		Print("GZ_Play: " + why + ": play-world lists emptied");
		s_World = null;
		GZ_TunnelExposureComponent.ForgetWorld(true);
		GZ_UndergroundFogComponent.ForgetWorld();
		GZ_PowerGrid.ForgetWorld();
		GZ_ClotheslineRegistry.ForgetWorld();
		GZ_WallVariantComponent.ForgetWorld();
		GZ_FallenDoorFall.ForgetWorld();
		GZ_DripComponent.ForgetWorld();
		GZ_CaveEar.ForgetWorld();
		GZ_NuttyPuttyTrapComponent.ForgetWorld(true);
		GZ_SceneCost.ForgetWorld(true);
		GZ_MinaretRenderBenchmark.Cleanup(true);
	}
}
