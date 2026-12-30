//! Finds what a view costs, in play mode (net API handler GZ_WB_SceneCost, runner Docs/scene_cost.py): holds a camera still,
//! sorts everything with a model into groups by prefab path, and hides or shows a group so the frame time can be compared.
//! Works on the play world only, saves nothing. Does nothing until the handler calls it.
class GZ_SceneCost
{
	static const int GROUPS = 8;	// 0 cliffs, 1 stones, 2 trees, 3 bushes and plants, 4 structures and props, 5 tunnels, 6 the rest, 7 the cliffs' own stones
	static const int SHADOWS = 100;	// not a group: the sun's shadows

	protected static ref array<IEntity> s_aEntities;
	protected static ref array<int> s_aGroup;
	protected static ref array<LightEntity> s_aSun;
	protected static ref map<string, int> s_mKnown;
	protected static CameraBase s_Cam;
	protected static CameraBase s_Prev;
	protected static ArmaReforgerScripted s_Game;
	protected static int s_iLast;
	protected static ref array<int> s_aFrames = {};
	protected static float s_fSpin;			// degrees a second
	protected static float s_fYaw;
	protected static vector s_vAngles;

	//------------------------------------------------------------------------------------------------
	static bool Ready()
	{
		return s_aEntities && s_Game == GetGame() && !GZ_Play.Gone() && GZ_Play.In(null);
	}

	//------------------------------------------------------------------------------------------------
	static string Begin(vector position, vector angles)
	{
		ArmaReforgerScripted game = GetGame();
		if (!game || !GZ_Play.In(null) || !game.GetWorld() || !game.GetCameraManager())
			return "not in play";

		s_Game = game;
		s_aEntities = {};
		s_aGroup = {};
		s_aSun = {};
		s_mKnown = new map<string, int>();
		game.GetWorld().QueryEntitiesByAABB("-6000 -2000 -6000", "8000 5000 8000", Collect, null, EQueryEntitiesFlags.ALL);

		if (!s_Cam)
		{
			EntitySpawnParams params = new EntitySpawnParams();
			params.TransformMode = ETransformMode.WORLD;
			Math3D.MatrixIdentity4(params.Transform);
			params.Transform[3] = position;
			s_Cam = CameraBase.Cast(game.SpawnEntity(CameraBase, game.GetWorld(), params));
			s_Prev = game.GetCameraManager().CurrentCamera();
		}

		if (!s_Cam)
			return "no camera";

		game.GetCameraManager().SetCamera(s_Cam);
		Look(position, angles);
		game.GetCallqueue().Remove(Tick);
		game.GetCallqueue().CallLater(Tick, 0, true);
		return Counts();
	}

	//------------------------------------------------------------------------------------------------
	static void Look(vector position, vector angles)
	{
		if (!s_Cam)
			return;

		s_Cam.SetOrigin(position);
		s_Cam.SetAngles(angles);
		s_vAngles = angles;
		s_fYaw = angles[1];
	}

	//------------------------------------------------------------------------------------------------
	//! Turns the camera on the spot, degrees a second; 0 stops it
	static void Spin(float speed)
	{
		s_fSpin = speed;
	}

	//------------------------------------------------------------------------------------------------
	//! Fixes a group at one level of detail; -1 gives it back to the engine
	static int FixLod(int group, int lod)
	{
		int changed = 0;
		foreach (int i, IEntity entity : s_aEntities)
		{
			if (!entity || s_aGroup[i] != group)
				continue;

			entity.SetFixedLOD(lod);
			changed++;
		}

		return changed;
	}

	//------------------------------------------------------------------------------------------------
	protected static bool Collect(IEntity entity)
	{
		LightEntity light = LightEntity.Cast(entity);
		if (light && entity.Type().ToString().Contains("WorldLight"))
			s_aSun.Insert(light);

		if (!entity.GetVObject() || (entity.GetFlags() & EntityFlags.VISIBLE) == 0)
			return true;

		if (ChimeraCharacter.Cast(entity.GetRootParent()) || CameraBase.Cast(entity))
			return true;

		string name = PrefabOf(entity);
		int group;
		if (!s_mKnown.Find(name, group))
		{
			group = GroupOf(name);
			s_mKnown.Insert(name, group);
		}

		if (group == 0 && entity.GetParent())		// a cliff prefab's debris stones
			group = 7;

		s_aEntities.Insert(entity);
		s_aGroup.Insert(group);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The entity's own prefab; a part without one counts as its parent
	protected static string PrefabOf(IEntity entity)
	{
		while (entity)
		{
			EntityPrefabData data = entity.GetPrefabData();
			if (data && data.GetPrefabName() != "")
				return data.GetPrefabName();

			entity = entity.GetParent();
		}

		return "";
	}

	//------------------------------------------------------------------------------------------------
	protected static int GroupOf(string name)
	{
		if (name.Contains("/Cliffs/") || name.Contains("Cliff_"))
			return 0;
		if (name.Contains("/Tunnels/"))
			return 5;
		if (name.Contains("/Rocks/") || name.Contains("/Stones/"))
			return 1;
		if (name.Contains("/Tree/") || name.Contains("/Trees/"))
			return 2;
		if (name.Contains("/Vegetation/"))
			return 3;
		if (name.Contains("/Structures/") || name.Contains("/Props/") || name.Contains("/Walls/") || name.Contains("/Infrastructure/"))
			return 4;
		return 6;
	}

	//------------------------------------------------------------------------------------------------
	//! Shows or hides a group, only what is farther than fromDistance metres from the camera. Answers how many it changed
	static int Show(int group, bool show, float fromDistance)
	{
		if (!Ready())
			return -1;

		if (group == SHADOWS)
		{
			foreach (LightEntity sun : s_aSun)
			{
				if (sun)
					sun.SetCastShadow(show);
			}

			return s_aSun.Count();
		}

		int changed = 0;
		vector eye = s_Cam.GetOrigin();
		float far = fromDistance * fromDistance;
		foreach (int i, IEntity entity : s_aEntities)
		{
			if (!entity || s_aGroup[i] != group)
				continue;

			if (fromDistance > 0 && vector.DistanceSq(entity.GetOrigin(), eye) < far)
				continue;

			if (show)
				entity.SetFlags(EntityFlags.VISIBLE, false);
			else
				entity.ClearFlags(EntityFlags.VISIBLE, false);

			entity.Update();
			changed++;
		}

		return changed;
	}

	//------------------------------------------------------------------------------------------------
	protected static void Tick()
	{
		if (!Ready())
		{
			ForgetWorld(GZ_Play.Gone());
			return;
		}

		int now = System.GetTickCount();
		int dt = now - s_iLast;
		s_aFrames.Insert(dt);
		s_iLast = now;
		if (s_fSpin == 0 || !s_Cam)
			return;

		s_fYaw += s_fSpin * Math.Min(dt, 200) * 0.001;
		while (s_fYaw > 180)
		{
			s_fYaw -= 360;
		}

		vector angles = s_vAngles;
		angles[1] = s_fYaw;
		s_Cam.SetAngles(angles);
	}

	//------------------------------------------------------------------------------------------------
	static void Reset()
	{
		s_aFrames.Clear();
		s_iLast = System.GetTickCount();
	}

	//------------------------------------------------------------------------------------------------
	static void Read(out int frames, out float average, out float median, out int slowest)
	{
		array<int> sorted = {};
		sorted.Copy(s_aFrames);
		frames = sorted.Count();
		if (frames == 0)
			return;

		sorted.Sort();
		int total = 0;
		foreach (int ms : sorted)
		{
			total += ms;
		}

		average = total / (float)frames;
		median = sorted[frames / 2];
		slowest = sorted[frames - 1];
	}

	//------------------------------------------------------------------------------------------------
	//! Every frame's time since the reset, in order
	static string Frames()
	{
		string text;
		foreach (int ms : s_aFrames)
		{
			text += ms.ToString() + " ";
		}

		return text;
	}

	//------------------------------------------------------------------------------------------------
	static string Counts()
	{
		array<int> counts = {0, 0, 0, 0, 0, 0, 0, 0};
		foreach (int group : s_aGroup)
		{
			counts[group] = counts[group] + 1;
		}

		string text = "suns " + s_aSun.Count();
		foreach (int g, int count : counts)
		{
			text += string.Format(" g%1=%2", g, count);
		}

		return text;
	}

	//------------------------------------------------------------------------------------------------
	//! IsRendered() only answers for an entity with SET_RENDERED: call this, wait a few frames, then WriteDrawn
	static void MarkForCount()
	{
		foreach (IEntity entity : s_aEntities)
		{
			if (entity)
				entity.SetFlags(EntityFlags.SET_RENDERED, false);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A line for each prefab: group|drawn|in the world|prefab
	static int WriteDrawn(string path)
	{
		map<string, int> drawn = new map<string, int>();
		map<string, int> all = new map<string, int>();
		int total = 0;
		foreach (IEntity entity : s_aEntities)
		{
			if (!entity)
				continue;

			string name = PrefabOf(entity);
			if (entity.GetParent())
				name = name + " (part)";

			all.Set(name, all.Get(name) + 1);
			if (!entity.IsRendered())
				continue;

			drawn.Set(name, drawn.Get(name) + 1);
			total++;
		}

		FileHandle file = FileIO.OpenFile(path, FileMode.WRITE);
		if (!file)
			return -1;

		foreach (string prefab, int count : all)
		{
			file.WriteLine(string.Format("%1|%2|%3|%4", GroupOf(prefab), drawn.Get(prefab), count, prefab));
		}

		file.Close();
		return total;
	}

	//------------------------------------------------------------------------------------------------
	//! Before Play stops (worldGone = false) or after Workbench drops the play world (worldGone = true)
	static void ForgetWorld(bool worldGone = false)
	{
		ArmaReforgerScripted game = GetGame();
		if (game && game.GetCallqueue())
			game.GetCallqueue().Remove(Tick);

		if (!worldGone && Ready() && s_Cam)
		{
			if (s_Prev)
				game.GetCameraManager().SetCamera(s_Prev);

			delete s_Cam;
		}

		s_fSpin = 0;
		s_Cam = null;
		s_Prev = null;
		s_Game = null;
		s_aEntities = null;
		s_aGroup = null;
		s_aSun = null;
		s_mKnown = null;
		s_aFrames.Clear();
	}

	//------------------------------------------------------------------------------------------------
	//! Before Play stops: puts the camera back and lets go of every entity
	static void End()
	{
		ForgetWorld(false);
	}
}
