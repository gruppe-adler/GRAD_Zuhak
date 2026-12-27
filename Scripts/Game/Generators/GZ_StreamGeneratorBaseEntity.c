[EntityEditorProps(category: "GameScripted/Generators", description: "Shared parts of the river reach and dry wash generators", dynamicBox: true, visible: false)]
class GZ_StreamGeneratorBaseEntityClass : SCR_LineGeneratorBaseEntityClass
{
}

//! What the river reach and dry wash generators share: when to run, preview, stones sized by their bounds and partly
//! buried, noise for colonies, things to keep clear of
class GZ_StreamGeneratorBaseEntity : SCR_LineGeneratorBaseEntity
{
	[Attribute(defvalue: "1", desc: "Only draw the outlines, place nothing and delete nothing", category: "Run")]
	protected bool m_bPreviewOnly;

	[Attribute(defvalue: "0", desc: "Tick to run again (the box clears itself)", category: "Run")]
	protected bool m_bRegenerate; //!< used as a button, never saved to the layer

#ifdef WORKBENCH

	protected static const float STONE_MAX = 1.1;			//!< [m] biggest a stone may grow to break the surface
	protected static const float COLONY_SIZE = 14;			//!< [m] usual length of plant colonies and gaps along the bank

	protected ref SCR_DebugShapeManager m_PreviewShapes;
	protected ref map<string, vector> m_mBoundsMin;
	protected ref map<string, vector> m_mBoundsMax;
	protected ref SCR_ObstacleDetector m_Obstacles;
	protected int m_iStones;
	protected int m_iPlants;
	protected int m_iStonesAllowed;
	protected int m_iPlantsAllowed;

	// the last stone placed
	protected vector m_vStonePosition;
	protected vector m_vStoneMiddle;		//!< from its origin, unturned
	protected vector m_vStoneExtent;
	protected float m_fStoneYaw;
	protected string m_sStonePrefab;

	//------------------------------------------------------------------------------------------------
	//! Name in the log
	protected string Label()
	{
		return "GZ stream";
	}

	//------------------------------------------------------------------------------------------------
	//! Reads the ground along the line, changes nothing
	//! \return false if there is nothing to work on (the reason is in the log)
	protected bool Measure(WorldEditorAPI api)
	{
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawPreview();

	//------------------------------------------------------------------------------------------------
	protected void Report();

	//------------------------------------------------------------------------------------------------
	protected void Dress(WorldEditorAPI api);

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		super.OnShapeChangedInternal(shapeEntitySrc, shapeEntity, mins, maxes);
		Run();
	}

	//------------------------------------------------------------------------------------------------
	protected override bool _WB_OnKeyChanged(BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (!super._WB_OnKeyChanged(src, key, ownerContainers, parent))
			return false;

		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring())
			return true;

		if (key == "coords" || key == "angles" || key == "scale")
			return true;

		IEntitySource source = api.EntityToSource(this);
		if (key == "m_bRegenerate")
			source.ClearVariable("m_bRegenerate");

		BaseContainerTools.WriteToInstance(this, source);

		if (m_ParentShapeSource)
		{
			if (!OnButton(api, source, key))
				Run();
		}
		else
			PrintFormat("%1: put me inside a spline or polyline first", Label(), level: LogLevel.WARNING);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! For tick boxes that work as buttons
	//! \return true if the key was one and nothing else has to run
	protected bool OnButton(WorldEditorAPI api, IEntitySource source, string key)
	{
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void Run()
	{
		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring() || !api.AreGeneratorEventsEnabled() || !m_ParentShapeSource)
			return;

		m_PreviewShapes = new SCR_DebugShapeManager(); // the old drawing goes with the old manager
		if (!Measure(api))
			return;

		DrawPreview();
		Report();

		if (!m_bPreviewOnly && m_bEnableGeneration)
			Dress(api);
	}

	//------------------------------------------------------------------------------------------------
	protected array<vector> WorldCurve(notnull ShapeEntity shape)
	{
		array<vector> result = {};
		shape.GenerateTesselatedShape(result);
		for (int i = 0, count = result.Count(); i < count; i++)
		{
			result[i] = shape.CoordToParent(result[i]);
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[out] distance on the ground plane from the position to the path
	//! \return metres along the path of the closest place
	protected float Nearest(notnull array<vector> path, vector position, out float distance)
	{
		distance = 1000000;
		float result;
		float along;
		for (int i = 1, count = path.Count(); i < count; i++)
		{
			vector from = path[i - 1];
			vector part = path[i] - from;
			vector to = position - from;
			part[1] = 0;
			to[1] = 0;
			float length = part.Length();
			if (length < 0.001)
				continue;

			float share = Math.Clamp(vector.Dot(part, to) / (length * length), 0, 1);
			vector miss = to - part * share;
			float missLength = miss.Length();
			if (missLength < distance)
			{
				distance = missLength;
				result = along + share * length;
			}

			along += length;
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] from lowest corner of the box the generator works in
	//! \param[in] to highest corner
	protected void SetupObstacles(vector from, vector to, bool avoidRivers)
	{
		m_Obstacles = new SCR_ObstacleDetector();
		m_Obstacles.SetAvoidRoads(true);
		m_Obstacles.SetAvoidTracks(true);
		m_Obstacles.SetAvoidPowerLines(true);
		m_Obstacles.SetAvoidRivers(avoidRivers);
		m_Obstacles.SetAvoidObjects(true);
		m_Obstacles.SetAvoidObjectsDetectionRadius(0.5);
		m_Obstacles.SetAvoidObjectsDetectionHeight(4);
		m_Obstacles.RefreshObstaclesByAABB(from - Vector(30, 30, 30), to + Vector(30, 30, 30));
	}

	//------------------------------------------------------------------------------------------------
	//! Whole number that is this value on average
	protected int Chance(RandomGenerator random, float wanted)
	{
		int result = Math.Floor(wanted);
		if (random.RandFloat01() < wanted - result)
			result++;

		return result;
	}

	//------------------------------------------------------------------------------------------------
	protected IEntitySource Spawn(WorldEditorAPI api, IEntitySource source, string prefab, vector position, float yaw, float scale, float pitch = 0, float roll = 0)
	{
		IEntitySource entity = api.CreateEntity(prefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(position), vector.Zero);
		if (!entity)
			return null;

		float ownYaw = GetYawPitchRoll()[0];
		api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", pitch, yaw - ownYaw, roll));
		if (scale != 1)
			api.SetVariableValue(entity, null, "scale", scale.ToString());

		return entity;
	}

	//------------------------------------------------------------------------------------------------
	//! A stone of a given size, part of it buried
	//! \param[in] size longest horizontal side [m]
	//! \param[in] sink buried share of its height
	//! \param[in] depth of the water there [m]
	//! \param[in] rise the stone is made big enough to stand this far out of the water, 0 = as big as it comes [m]
	protected bool SpawnStone(WorldEditorAPI api, IEntitySource source, RandomGenerator random, string prefab, vector position, float size, float sink, float depth = 0, float rise = 0)
	{
		if (m_iStones >= m_iStonesAllowed)
			return false;

		position[1] = api.GetWorld().GetSurfaceY(position[0], position[2]);
		float yaw = random.RandFloatXY(0, 360);
		IEntitySource entity = Spawn(api, source, prefab, position, yaw, 1, random.RandFloatXY(-8, 8), random.RandFloatXY(-8, 8));
		if (!entity)
			return false;

		// the models differ in size, so each is measured once
		vector boundsMin;
		vector boundsMax;
		if (!m_mBoundsMin.Find(prefab, boundsMin) || !m_mBoundsMax.Find(prefab, boundsMax))
		{
			IEntity instance = api.SourceToEntity(entity);
			if (instance)
				instance.GetBounds(boundsMin, boundsMax);

			m_mBoundsMin.Set(prefab, boundsMin);
			m_mBoundsMax.Set(prefab, boundsMax);
		}

		vector extent = boundsMax - boundsMin;
		float longest = Math.Max(extent[0], extent[2]);
		if (longest < 0.02 || extent[1] < 0.01)
		{
			api.DeleteEntity(entity);
			return false;
		}

		float scale = size / longest;
		if (rise > 0 && depth > 0)
		{
			float needed = (depth + rise) / (extent[1] * (1 - sink));
			if (needed * longest <= Math.Max(size, STONE_MAX))
				scale = Math.Max(scale, needed);
		}

		position[1] = position[1] - (boundsMin[1] + extent[1] * sink) * scale;
		api.SetVariableValue(entity, null, "coords", CoordToLocal(position).ToString(false));
		api.SetVariableValue(entity, null, "scale", scale.ToString());
		m_iStones++;
		m_vStonePosition = position;
		m_vStoneMiddle = 0.5 * (boundsMin + boundsMax) * scale;
		m_vStoneExtent = extent * scale;
		m_fStoneYaw = yaw;
		m_sStonePrefab = prefab;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected string Pick(RandomGenerator random, notnull array<string> prefabs)
	{
		return prefabs[random.RandInt(0, prefabs.Count())];
	}

	//------------------------------------------------------------------------------------------------
	//! A stone that can stand up: no flat slabs
	protected string PickStanding(RandomGenerator random, notnull array<string> prefabs)
	{
		string prefab = Pick(random, prefabs);
		while (prefab.Contains("Slab"))
		{
			prefab = Pick(random, prefabs);
		}

		return prefab;
	}

	//------------------------------------------------------------------------------------------------
	//! Slow noise along one bank, 0..1
	//! \param[in] size length of colonies and gaps [m]
	protected float Colony(float along, int side, int species, float size = COLONY_SIZE)
	{
		float at = along / size + 100;
		int cell = Math.Floor(at);
		float share = at - cell;
		share = share * share * (3 - 2 * share);
		int row = 7 * species + side;
		return Math.Lerp(Hash(cell, row), Hash(cell + 1, row), share);
	}

	//------------------------------------------------------------------------------------------------
	protected float Hash(int cell, int row)
	{
		float value = Math.Sin(cell * 12.9898 + row * 78.233 + m_iSeed * 0.317) * 4375.85;
		return value - Math.Floor(value);
	}

#endif // WORKBENCH
}
