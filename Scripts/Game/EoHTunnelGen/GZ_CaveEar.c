//! Keeps the echo steady while somebody walks through our tunnels (Docs/CaveAudio.md).
//! Every piece brings its own invisible sound room. The engine adds half a metre around each room that counts as outdoors, so at
//! some joints it reports "outdoors" for about 0.3 s: the echo stops and the wind from outside comes up. As long as the camera
//! is below ground and close to the last place that was indoors, the last values stay.
class GZ_CaveEar
{
	protected static const ResourceName VARIABLES = "{A60F08955792B575}Sounds/_SharedData/Variables/GlobalVariables.conf";
	protected static const float REACH = 0.9;       // m from the last place indoors
	protected static const float HELD = 0.999;      // marks a value set here: anything else comes from the engine (every 0.3 s)

	protected static bool s_bKnown;
	protected static vector s_vLast;
	protected static float s_fSize;

	//------------------------------------------------------------------------------------------------
	//! Once for each game, from GZ_Play
	static void Start(notnull ArmaReforgerScripted game)
	{
		s_bKnown = false;
		if (System.IsConsoleApp())
			return;

		game.GetCallqueue().CallLater(Tick, 0, true);
	}

	//------------------------------------------------------------------------------------------------
	static void ForgetWorld()
	{
		s_bKnown = false;
	}

	//------------------------------------------------------------------------------------------------
	protected static void Tick()
	{
		if (GZ_Play.Gone())
			return;

		BaseWorld world = GetGame().GetWorld();
		if (!world)
			return;

		float interior = AudioSystem.GetVariableValue("GInterior", VARIABLES);
		if (Math.AbsFloat(interior - HELD) < 0.0002)
			return;

		vector camera[4];
		world.GetCurrentCamera(camera);
		if (interior > 0.05)
		{
			s_bKnown = true;
			s_vLast = camera[3];
			s_fSize = AudioSystem.GetVariableValue("GRoomSize", VARIABLES);
			return;
		}

		if (!s_bKnown)
			return;

		if (vector.Distance(camera[3], s_vLast) > REACH || world.GetSurfaceY(camera[3][0], camera[3][2]) < camera[3][1])
		{
			s_bKnown = false;
			return;
		}

		AudioSystem.SetVariableByName("GInterior", HELD, VARIABLES);
		AudioSystem.SetVariableByName("GRoomSize", s_fSize, VARIABLES);
	}
}
