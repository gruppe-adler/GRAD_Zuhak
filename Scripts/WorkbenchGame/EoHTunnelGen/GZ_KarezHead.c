//! The karez shaft head follows the ground (user 2026-12-22: the caps sat flat on sloped terrain). Its up axis is the
//! plane through the terrain around the shaft, its turn is random (no two heads alike), and it is sunk so that no part
//! of its rim floats over the ground. The shaft segments below stay upright.
class GZ_KarezHead
{
	static const ResourceName PREFAB = "{984A67F4D66EFE25}Prefabs/Tunnels/Karez/Karez_ShaftHead.et";
	static const float SAMPLE_RADIUS = 3.5;		// where the slope is measured (the spoil heap is about 10 m across since 2026-12-23; was 5.6)
	static const float RIM_RADIUS = 4.2;		// where it is checked for floating
	static const float SKIRT = 0.5;				// metres the heap reaches under the ground at its edge: that much unevenness needs no sinking
	static const float MAX_TILT = 25;			// degrees; on steeper ground the head is sunk deeper instead
	static const float MAX_SINK = 0.6;			// metres

	// which signs the editor wants on angleX / angleY / angleZ for a matrix from Math3D.MatrixToAngles (found by reading
	// the placed head back; the canal tool and the snap tool each had to find their own sign)
	protected static int s_iSigns = -1;

	//------------------------------------------------------------------------------------------------
	//! Where the head's origin (and the shaft's collar in it) goes: the ground at the shaft less the sinking
	static float OriginY(WorldEditorAPI api, vector shaftPos, float surfaceY)
	{
		return surfaceY - Sink(api, shaftPos, surfaceY, GroundUp(api, shaftPos, surfaceY));
	}

	//------------------------------------------------------------------------------------------------
	//! Places the head over the shaft at (shaftPos x/z, surfaceY). Call inside an entity action
	static IEntitySource Place(WorldEditorAPI api, vector shaftPos, float surfaceY, int layer)
	{
		IEntitySource src = api.CreateEntity(PREFAB, "", layer, null, Vector(shaftPos[0], surfaceY, shaftPos[2]), vector.Zero);
		if (src)
			Fit(api, src, Math.RandomFloat(0, 360));

		return src;
	}

	//------------------------------------------------------------------------------------------------
	//! Puts a placed head (new or old) on the ground at its x/z: tilted with the slope, turned by turnDeg, sunk. True if
	//! the placed head's up axis matches the ground
	static bool Fit(WorldEditorAPI api, IEntitySource src, float turnDeg)
	{
		IEntity entity = api.SourceToEntity(src);
		if (!entity)
			return false;

		vector at = entity.GetOrigin();
		float surfaceY;
		if (!api.TryGetTerrainSurfaceY(at[0], at[2], surfaceY))
			return false;

		vector up = GroundUp(api, at, surfaceY);
		float sink = Sink(api, at, surfaceY, up);
		float turn = turnDeg * Math.DEG2RAD;
		vector forward = Vector(Math.Sin(turn), 0, Math.Cos(turn));
		forward = forward - up * vector.Dot(forward, up);
		forward.Normalize();
		vector mat[4];
		Math3D.DirectionAndUpMatrix(forward, up, mat);
		vector axes[3];
		axes[0] = mat[0];
		axes[1] = mat[1];
		axes[2] = mat[2];
		vector ypr = Math3D.MatrixToAngles(axes);
		vector angles = Vector(ypr[1], ypr[0], ypr[2]);
		vector pos = Vector(at[0], surfaceY - sink, at[2]);
		api.SetVariableValue(src, null, "coords", pos.ToString(false));

		// the known signs first, then all eight until the head's up axis is the ground's
		for (int attempt = -1; attempt < 8; attempt++)
		{
			int signs = attempt;
			if (attempt < 0)
			{
				if (s_iSigns < 0)
					continue;

				signs = s_iSigns;
			}

			vector tryAngles = Vector(angles[0] * Sign(signs, 0), angles[1] * Sign(signs, 1), angles[2] * Sign(signs, 2));
			api.SetVariableValue(src, null, "angles", tryAngles.ToString(false));
			entity = api.SourceToEntity(src);
			if (!entity)
				return false;

			vector placed[4];
			entity.GetWorldTransform(placed);
			if (vector.Dot(placed[1], up) >= 0.995)
			{
				if (s_iSigns != signs)
					Print("GZ_KarezHead: angle signs " + signs.ToString() + " make the head follow the ground");

				s_iSigns = signs;
				return true;
			}
		}

		Print("GZ_KarezHead: no angle signs made the head follow the ground " + up.ToString(), LogLevel.WARNING);
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected static float Sign(int signs, int axis)
	{
		if ((signs >> axis) & 1)
			return -1;

		return 1;
	}

	//------------------------------------------------------------------------------------------------
	//! The up direction of the ground around the shaft (four samples), tilted at most MAX_TILT
	static vector GroundUp(WorldEditorAPI api, vector center, float centerY)
	{
		float r = SAMPLE_RADIUS;
		float east = Height(api, center[0] + r, center[2], centerY);
		float west = Height(api, center[0] - r, center[2], centerY);
		float north = Height(api, center[0], center[2] + r, centerY);
		float south = Height(api, center[0], center[2] - r, centerY);
		vector up = Vector(-(east - west) / (2 * r), 1, -(north - south) / (2 * r));
		up.Normalize();
		float tilt = Math.Acos(Math.Clamp(up[1], -1, 1)) * Math.RAD2DEG;
		if (tilt <= MAX_TILT)
			return up;

		vector flat = Vector(up[0], 0, up[2]);
		flat.Normalize();
		float limit = MAX_TILT * Math.DEG2RAD;
		return flat * Math.Sin(limit) + Vector(0, Math.Cos(limit), 0);
	}

	//------------------------------------------------------------------------------------------------
	//! How far the head goes down so that its rim does not float anywhere over the ground (eight points round it)
	static float Sink(WorldEditorAPI api, vector center, float centerY, vector up)
	{
		float sink = 0;
		for (int i = 0; i < 8; i++)
		{
			float a = i * 45 * Math.DEG2RAD;
			float dx = Math.Sin(a) * RIM_RADIUS;
			float dz = Math.Cos(a) * RIM_RADIUS;
			float ground = Height(api, center[0] + dx, center[2] + dz, centerY);
			float rim = centerY - (up[0] * dx + up[2] * dz) / up[1];
			sink = Math.Max(sink, rim - ground - SKIRT);
		}

		return Math.Clamp(sink, 0, MAX_SINK);
	}

	//------------------------------------------------------------------------------------------------
	protected static float Height(WorldEditorAPI api, float x, float z, float fallback)
	{
		float y;
		if (api.TryGetTerrainSurfaceY(x, z, y))
			return y;

		return fallback;
	}
}

//! Puts every karez shaft head already in the world on the ground: tilted with the slope, sunk so no rim floats, each
//! turned at random. One undo step. Heads placed before 2026-12-22 sat flat
[WorkbenchPluginAttribute(name: "GZ Karez: fit shaft heads to the ground", description: "Tilts every Karez_ShaftHead in the world with the terrain under it and sinks it so its rim does not float", wbModules: {"WorldEditor"})]
class GZ_KarezHeadFitPlugin : WorkbenchPlugin
{
	override void Run()
	{
		WorldEditor we = Workbench.GetModule(WorldEditor);
		if (!we)
			return;

		WorldEditorAPI api = we.GetApi();
		array<IEntitySource> heads = {};
		array<IEntitySource> collars = {};
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (!src)
				continue;

			if (IsOf(src, "Prefabs/Tunnels/Karez/Karez_ShaftHead.et"))
				heads.Insert(src);
			else if (IsOf(src, "Prefabs/Tunnels/Karez/Karez_ShaftCollar"))
				collars.Insert(src);
		}

		int fitted = 0;
		api.BeginEntityAction("GZ Karez: fit shaft heads");
		foreach (IEntitySource head : heads)
		{
			if (GZ_KarezHead.Fit(api, head, Math.RandomFloat(0, 360)))
				fitted++;

			if (!FitCollar(api, head, collars))
				Print("GZ Karez: a shaft head has no Karez_ShaftCollar in it (built before 2026-12-23): place the K_Shaft again to get one", LogLevel.WARNING);
		}

		api.EndEntityAction();
		Print(string.Format("GZ Karez: %1 of %2 shaft heads fitted to the ground", fitted, heads.Count()));
	}

	//------------------------------------------------------------------------------------------------
	//! The collar (the upright end of the shaft) inside a head goes to the head's height. False if there is none
	protected bool FitCollar(WorldEditorAPI api, IEntitySource head, array<IEntitySource> collars)
	{
		IEntity headEntity = api.SourceToEntity(head);
		if (!headEntity)
			return false;

		vector at = headEntity.GetOrigin();
		foreach (IEntitySource collar : collars)
		{
			IEntity entity = api.SourceToEntity(collar);
			if (!entity)
				continue;

			vector pos = entity.GetOrigin();
			if (Math.AbsFloat(pos[0] - at[0]) > 0.3 || Math.AbsFloat(pos[2] - at[2]) > 0.3)
				continue;

			pos[1] = at[1];
			api.SetVariableValue(collar, null, "coords", pos.ToString(false));
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsOf(IEntitySource src, string path)
	{
		BaseContainer ancestor = src.GetAncestor();
		while (ancestor)
		{
			if (ancestor.GetResourceName().Contains(path))
				return true;

			ancestor = ancestor.GetAncestor();
		}

		return false;
	}
}
