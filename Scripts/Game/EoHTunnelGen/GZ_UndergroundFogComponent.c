[ComponentEditorProps(category: "EoH/Tunnels", description: "Switches the fog off while the camera is inside this underground prefab")]
class GZ_UndergroundFogComponentClass : ScriptComponentClass
{
}

class GZ_UndergroundFogComponent : ScriptComponent
{
	[Attribute("1", UIWidgets.CheckBox, "Fog is switched off while the camera is inside this prefab")]
	protected bool m_bDisableFog;

	[Attribute("0.5", UIWidgets.EditBox, "Metres added around the model's box, so the fog does not flicker at joints")]
	protected float m_fMargin;

	protected static const int CHECK_MS = 200;
	protected static ref array<GZ_UndergroundFogComponent> s_aPieces;
	protected static bool s_bFogOff;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		ArmaReforgerScripted game = GetGame();
		if (!m_bDisableFog || !game || !GZ_Play.In(owner) || System.IsConsoleApp())
			return;

		if (!s_aPieces)
		{
			s_aPieces = {};
			s_bFogOff = false;
			game.GetCallqueue().CallLater(Tick, CHECK_MS, true);
		}

		s_aPieces.Insert(this);
	}

	//------------------------------------------------------------------------------------------------
	//! The world is about to be torn down (GZ_TunnelPlayHook): forget its pieces while they still exist. The play world's
	//! entities are freed without OnDelete, and a list left full read freed memory later (see GZ_TunnelExposureComponent.ForgetWorld)
	static void ForgetWorld()
	{
		if (!s_aPieces)
			return;

		ArmaReforgerScripted game = GetGame();
		if (game)
			game.GetCallqueue().Remove(Tick);

		s_aPieces = null;
		s_bFogOff = false;
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		if (!s_aPieces)
			return;

		s_aPieces.RemoveItem(this);
		if (!s_aPieces.IsEmpty())
			return;

		s_aPieces = null;
		ArmaReforgerScripted game = GetGame();
		if (!game)
			return;

		game.GetCallqueue().Remove(Tick);
		SetFogOff(owner.GetWorld(), false);
	}

	//------------------------------------------------------------------------------------------------
	protected bool Contains(vector worldPos)
	{
		IEntity owner = GetOwner();
		if (!owner)
			return false;

		vector mins, maxs;
		owner.GetBounds(mins, maxs);
		vector local = owner.CoordToLocal(worldPos);
		for (int i = 0; i < 3; i++)
		{
			if (local[i] < mins[i] - m_fMargin || local[i] > maxs[i] + m_fMargin)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected static void Tick()
	{
		ArmaReforgerScripted game = GetGame();
		if (!game || !s_aPieces || GZ_Play.Gone())
			return;

		BaseWorld world = game.GetWorld();
		if (!world)
			return;

		vector camera[4];
		world.GetCurrentCamera(camera);

		bool inside = false;
		foreach (GZ_UndergroundFogComponent piece : s_aPieces)
		{
			if (piece && piece.Contains(camera[3]))
			{
				inside = true;
				break;
			}
		}

		SetFogOff(world, inside);
	}

	//------------------------------------------------------------------------------------------------
	protected static void SetFogOff(BaseWorld world, bool off)
	{
		if (off == s_bFogOff)
			return;

		ChimeraWorld chimera = ChimeraWorld.CastFrom(world);
		if (!chimera)
			return;

		TimeAndWeatherManagerEntity weather = chimera.GetTimeAndWeatherManager();
		if (!weather)
			return;

		weather.SetFogAmountOverride(off, 0);
		s_bFogOff = off;
	}
}