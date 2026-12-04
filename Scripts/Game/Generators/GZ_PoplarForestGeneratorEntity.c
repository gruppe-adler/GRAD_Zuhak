[EntityEditorProps(category: "GameScripted/Generators", description: "Poplar forest: the closer the trees stand, the longer their bare stems", dynamicBox: true, visible: true)]
class GZ_PoplarForestGeneratorEntityClass : SCR_AreaGeneratorBaseEntityClass
{
}

//! Place this entity as a child of a PolylineShapeEntity or SplineShapeEntity; the shape is read as closed.
//! 1. Trunk positions are scattered so that the forest has denser clumps and looser parts.
//! 2. Every trunk measures how close its nearest neighbours stand.
//! 3. The closer they stand, the more bare stem and the less crown its poplar gets. Trees at the edge and in gaps
//!    have fewer near neighbours, so they keep full, low crowns without any extra rule.
class GZ_PoplarForestGeneratorEntity : SCR_AreaGeneratorBaseEntity
{
	[Attribute(defvalue: "0", desc: "Tick to lay the forest out again (the box clears itself). With 'Randomise seed on use' the layout changes", category: "Forest")]
	protected bool m_bRegenerate; //!< used as a button, never saved to the layer

	[Attribute(defvalue: "4.1", uiwidget: UIWidgets.Slider, desc: "Typical distance between trunks [m]", params: "1.5 15 0.1", category: "Forest")]
	protected float m_fSpacing;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Clumping: 0 = even spacing, 1 = from half to double the typical distance", params: "0 1 0.05", category: "Forest")]
	protected float m_fVariation;

	[Attribute(defvalue: "30", uiwidget: UIWidgets.Slider, desc: "Size of the dense and loose patches [m]", params: "5 150 1", category: "Forest")]
	protected float m_fPatchSize;

	[Attribute(defvalue: "6000", desc: "Safety limit of trees for one forest", category: "Forest")]
	protected int m_iMaxTrees;

	[Attribute(defvalue: "2.1", uiwidget: UIWidgets.Slider, desc: "Neighbours this close [m] (average of the 5 nearest) or closer give the longest bare stems", params: "1 15 0.1", category: "Stem rule")]
	protected float m_fDenseDistance;

	[Attribute(defvalue: "5.7", uiwidget: UIWidgets.Slider, desc: "Neighbours this far apart [m] or farther give full crowns reaching low down", params: "2 30 0.1", category: "Stem rule")]
	protected float m_fOpenDistance;

	[Attribute(defvalue: "0.27", uiwidget: UIWidgets.Slider, desc: "Bare stem as a share of tree height where trees stand free (the models cover 0.2 to 0.69)", params: "0.2 0.69 0.01", category: "Stem rule")]
	protected float m_fStemOpen;

	[Attribute(defvalue: "0.62", uiwidget: UIWidgets.Slider, desc: "Bare stem as a share of tree height where trees stand close", params: "0.2 0.69 0.01", category: "Stem rule")]
	protected float m_fStemDense;

	[Attribute(defvalue: "4", uiwidget: UIWidgets.Slider, desc: "Smallest tree model used [m]", params: "2 18 1", category: "Trees")]
	protected float m_fMinHeight;

	[Attribute(defvalue: "18", uiwidget: UIWidgets.Slider, desc: "Tallest tree model used [m]. The longest stems exist only on tall models", params: "2 18 1", category: "Trees")]
	protected float m_fMaxHeight;

	[Attribute(defvalue: "0.4", uiwidget: UIWidgets.Slider, desc: "How readily bent trunks are picked, compared with straight ones", params: "0 1 0.05", category: "Trees")]
	protected float m_fBentWeight;

	[Attribute(defvalue: "0.15", uiwidget: UIWidgets.Slider, desc: "How readily the forked tree is picked", params: "0 1 0.05", category: "Trees")]
	protected float m_fForkedWeight;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "How readily the pollard is picked (a cut tree, so off in a forest)", params: "0 1 0.05", category: "Trees")]
	protected float m_fPollardWeight;

	[Attribute(defvalue: "35", uiwidget: UIWidgets.Slider, desc: "No trees on ground steeper than this [deg]", params: "5 90 1", category: "Trees")]
	protected float m_fMaxSlope;

	[Attribute(defvalue: "1.5", uiwidget: UIWidgets.Slider, desc: "Random lean of the trunks [deg]", params: "0 8 0.1", category: "Trees")]
	protected float m_fLean;

	[Attribute(defvalue: "0.05", uiwidget: UIWidgets.Slider, desc: "How deep trunks are set into the ground [m]", params: "-0.1 0.4 0.01", category: "Trees")]
	protected float m_fSink;

	[Attribute(defvalue: "0.3", uiwidget: UIWidgets.Slider, desc: "Hazel bushes per tree, more of them where the forest is open. 0 = trees only", params: "0 2 0.05", category: "Undergrowth")]
	protected float m_fBushesPerTree;

	[Attribute(defvalue: "1", desc: "Print how many trees were placed and their stem share by crowding", category: "Debug")]
	protected bool m_bPrintStats;

#ifdef WORKBENCH

	//! set by tools that create the generator, change its settings and then call Regenerate() once
	static bool s_bHold;

	protected static const string TREE_DIR = "Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_";
	protected static const string BUSH_DIR = "PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_";
	protected static const int KIND_STRAIGHT = 0;
	protected static const int KIND_BENT = 1;
	protected static const int KIND_FORKED = 2;
	protected static const int KIND_POLLARD = 3;
	protected static const int NEIGHBOURS = 5;       //!< crowding = average distance to this many nearest trunks
	protected static const int NOISE_CELLS = 32;
	protected static const int KEY_SPAN = 10000;     //!< grid key = x * KEY_SPAN + z
	protected static const int MAX_ATTEMPTS = 1000000;

	// the tree models, all five arrays in the same order
	protected static const ref array<string> TREE_NAMES = {
		"2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "12m", "15m",
		"6m_Bent", "7m_Bent", "8m_Bent", "9m_Bent",
		"9m_Stem35", "6m_Stem40", "7m_Stem45", "8m_Stem50",
		"12m_Stem55", "14m_Stem60", "16m_Stem65", "18m_Stem70",
		"Forked", "Pollard"
	};

	protected static const ref array<string> TREE_GUIDS = {
		"{68A5B4AC6839AB46}", "{87BC83D55091DB97}", "{2010CAE30294B0F0}", "{72348FDDF06D1CB8}", "{E0E9B5E5DE7C8291}",
		"{9ED307EC561D75F1}", "{AF1A5BBB0A8AFF07}", "{4AE46BE339FFB27A}", "{668A030ADF0AF900}", "{C22A31B8E78FD024}",
		"{B13A31380E72EE15}", "{C81926042EC53DA4}", "{A64242B305F4207D}", "{B826727CE36FCF22}",
		"{3E7F6BA16AE171A1}", "{3F073385D7BD65A5}", "{672501BCA5FA0D92}", "{886DB51B503808E8}",
		"{833C99EF1779C135}", "{519CFBB88027AD98}", "{FF9C8811811D63EF}", "{71AC52022F770C60}",
		"{35328705A2E1A620}", "{06326C2BFA2D9D05}"
	};

	//! height of the lowest crown over tree height, measured on the models
	protected static const ref array<float> TREE_STEMS = {
		0.27, 0.27, 0.29, 0.20, 0.28, 0.29, 0.30, 0.23, 0.29, 0.31,
		0.29, 0.28, 0.30, 0.23,
		0.35, 0.39, 0.44, 0.50,
		0.52, 0.58, 0.63, 0.69,
		0.27, 0.51
	};

	protected static const ref array<float> TREE_HEIGHTS = {
		2.1, 3.2, 4.2, 5.2, 6.7, 7.4, 8.2, 8.7, 12.0, 14.9,
		6.7, 7.5, 8.1, 8.7,
		8.8, 6.7, 7.4, 8.2,
		12.1, 14.0, 16.0, 17.9,
		8.1, 4.5
	};

	protected static const ref array<int> TREE_KINDS = {
		0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
		1, 1, 1, 1,
		0, 0, 0, 0,
		0, 0, 0, 0,
		2, 3
	};

	protected static const ref array<string> BUSHES = {
		"{B48B7DD4E1C5FE40}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_0.et",
		"{AD7EFA7B1214DD21}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_0l.et",
		"{A35E15EBC6033C07}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_1.et",
		"{DA7492F3E6B63251}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_1l.et",
		"{CF0A210B7AC7B329}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_2.et"
	};

	// working data of one generation
	protected ref array<float> m_aX;
	protected ref array<float> m_aZ;
	protected ref array<float> m_aRoom;                 //!< distance this trunk wants to its neighbours
	protected ref map<int, ref array<int>> m_mCells;
	protected ref array<float> m_aNoise;
	protected float m_fCell;

	//------------------------------------------------------------------------------------------------
	//! Lay the forest out again
	void Regenerate()
	{
		Generate(m_bRandomiseSeedOnUse);
	}

	//------------------------------------------------------------------------------------------------
	//! Generate again with the same seed, e.g. after the default settings have changed
	void Rebuild()
	{
		Generate(false);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeInitInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity)
	{
		super.OnShapeInitInternal(shapeEntitySrc, shapeEntity);
		if (!s_bHold)
			Generate(m_bRandomiseSeedOnUse);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		super.OnShapeChangedInternal(shapeEntitySrc, shapeEntity, mins, maxes);
		Generate(false);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnRegenerate()
	{
		Generate(false);
	}

	//------------------------------------------------------------------------------------------------
	protected override bool _WB_OnKeyChanged(BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (!super._WB_OnKeyChanged(src, key, ownerContainers, parent))
			return false;

		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring())
			return true;

		if (!key.StartsWith("m_")) // coords, flags and the like do not change the forest
			return true;

		IEntitySource source = api.EntityToSource(this);
		if (key == "m_bRegenerate")
			source.ClearVariable("m_bRegenerate");

		BaseContainerTools.WriteToInstance(this, source);

		if (!s_bHold && m_ParentShapeSource)
			Generate(key == "m_bRegenerate" && m_bRandomiseSeedOnUse);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Smooth value noise 0..1, stretched so that both ends actually occur
	protected float Noise(float x, float z, float size)
	{
		float fx = x / size;
		float fz = z / size;
		int ix = Math.Floor(fx);
		int iz = Math.Floor(fz);
		float tx = fx - ix;
		float tz = fz - iz;
		tx = tx * tx * (3 - 2 * tx);
		tz = tz * tz * (3 - 2 * tz);

		int x0 = ix % NOISE_CELLS;
		int x1 = (ix + 1) % NOISE_CELLS;
		int z0 = (iz % NOISE_CELLS) * NOISE_CELLS;
		int z1 = ((iz + 1) % NOISE_CELLS) * NOISE_CELLS;

		float low = Math.Lerp(m_aNoise[x0 + z0], m_aNoise[x1 + z0], tx);
		float high = Math.Lerp(m_aNoise[x0 + z1], m_aNoise[x1 + z1], tx);
		return Math.Clamp((Math.Lerp(low, high, tz) - 0.5) * 1.8 + 0.5, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	//! \return true if no placed trunk is too close to the spot
	protected bool HasRoom(float x, float z, float room)
	{
		int cx = Math.Floor(x / m_fCell);
		int cz = Math.Floor(z / m_fCell);
		array<int> cell;
		for (int a = cx - 1; a <= cx + 1; a++)
		{
			for (int b = cz - 1; b <= cz + 1; b++)
			{
				if (!m_mCells.Find(a * KEY_SPAN + b, cell))
					continue;

				foreach (int other : cell)
				{
					float dx = m_aX[other] - x;
					float dz = m_aZ[other] - z;
					float wanted = (room + m_aRoom[other]) * 0.5;
					if (dx * dx + dz * dz < wanted * wanted)
						return false;
				}
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void AddTrunk(float x, float z, float room)
	{
		int cx = Math.Floor(x / m_fCell);
		int cz = Math.Floor(z / m_fCell);
		int key = cx * KEY_SPAN + cz;
		array<int> cell;
		if (!m_mCells.Find(key, cell))
		{
			cell = new array<int>();
			m_mCells.Insert(key, cell);
		}

		cell.Insert(m_aX.Count());
		m_aX.Insert(x);
		m_aZ.Insert(z);
		m_aRoom.Insert(room);
	}

	//------------------------------------------------------------------------------------------------
	//! 0 = stands free, 1 = crowded; from the average distance to the nearest neighbours
	protected float Crowding(int index)
	{
		float openDistance = Math.Max(m_fOpenDistance, m_fDenseDistance + 0.1);
		array<float> nearest = {};
		for (int n = 0; n < NEIGHBOURS; n++)
		{
			nearest.Insert(openDistance); // a neighbour that is missing counts as far away
		}

		int cx = Math.Floor(m_aX[index] / m_fCell);
		int cz = Math.Floor(m_aZ[index] / m_fCell);
		int reach = Math.Ceil(openDistance / m_fCell);
		array<int> cell;
		for (int a = cx - reach; a <= cx + reach; a++)
		{
			for (int b = cz - reach; b <= cz + reach; b++)
			{
				if (!m_mCells.Find(a * KEY_SPAN + b, cell))
					continue;

				foreach (int other : cell)
				{
					if (other == index)
						continue;

					float dx = m_aX[other] - m_aX[index];
					float dz = m_aZ[other] - m_aZ[index];
					float distance = Math.Sqrt(dx * dx + dz * dz);

					int farthest = 0;
					for (int k = 1; k < NEIGHBOURS; k++)
					{
						if (nearest[k] > nearest[farthest])
							farthest = k;
					}

					if (distance < nearest[farthest])
						nearest[farthest] = distance;
				}
			}
		}

		float sum = 0;
		foreach (float value : nearest)
		{
			sum += value;
		}

		return Math.Clamp((openDistance - sum / NEIGHBOURS) / (openDistance - m_fDenseDistance), 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	protected float KindWeight(int kind)
	{
		if (kind == KIND_BENT)
			return m_fBentWeight;

		if (kind == KIND_FORKED)
			return m_fForkedWeight;

		if (kind == KIND_POLLARD)
			return m_fPollardWeight;

		return 1;
	}

	//------------------------------------------------------------------------------------------------
	//! Pick a model: first by the wanted bare stem share, then by the height the patch prefers
	protected int PickTree(float stem, float height)
	{
		array<float> weights = {};
		float total = 0;
		int nearest = -1;
		float nearestError = 10;
		foreach (int i, float share : TREE_STEMS)
		{
			float weight = KindWeight(TREE_KINDS[i]);
			if (TREE_HEIGHTS[i] < m_fMinHeight - 0.5 || TREE_HEIGHTS[i] > m_fMaxHeight + 0.5)
				weight = 0;

			if (weight > 0)
			{
				float error = Math.AbsFloat(share - stem);
				if (error < nearestError)
				{
					nearestError = error;
					nearest = i;
				}

				float stemFit = error / 0.08; // several models stay in the running, for variety
				float heightFit = (TREE_HEIGHTS[i] - height) / (0.3 * height);
				weight *= Math.Pow(2.718281828, -stemFit * stemFit) * (0.25 + Math.Pow(2.718281828, -heightFit * heightFit));
			}

			weights.Insert(weight);
			total += weight;
		}

		if (total < 0.0001)
			return nearest; // no model close to the wanted share: take the closest one

		float pick = m_RandomGenerator.RandFloat01() * total;
		foreach (int j, float value : weights)
		{
			pick -= value;
			if (value > 0 && pick <= 0)
				return j;
		}

		return nearest;
	}

	//------------------------------------------------------------------------------------------------
	//! Terrain height at the spot; false where nothing may grow (too steep or an obstacle)
	protected bool Ground(BaseWorld world, float x, float z, out vector position)
	{
		position = Vector(x, world.GetSurfaceY(x, z), z);
		vector sample = position;
		vector normal = SCR_TerrainHelper.GetTerrainNormal(sample, world);
		if (normal.LengthSq() > 0.001)
		{
			normal.Normalize();
			if (normal[1] < Math.Cos(m_fMaxSlope * Math.DEG2RAD))
				return false;
		}

		return !HasObstacle(position);
	}

	//------------------------------------------------------------------------------------------------
	protected IEntitySource Spawn(WorldEditorAPI api, IEntitySource source, ResourceName prefab, vector position, float pitch, float roll)
	{
		IEntitySource entity = api.CreateEntity(prefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(position), vector.Zero);
		if (entity)
			api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", pitch, m_RandomGenerator.RandFloat01() * 360, roll));

		return entity;
	}

	//------------------------------------------------------------------------------------------------
	protected void Generate(bool newSeed)
	{
		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring() || !api.AreGeneratorEventsEnabled() || !m_ParentShapeSource)
			return;

		if (!m_bEnableGeneration)
		{
			Print("GZ_PoplarForest: generation is disabled - tick it back on before saving", LogLevel.NORMAL);
			return;
		}

		array<vector> shape = GetWorldTesselatedShapePoints(m_ParentShapeSource);
		if (!shape || shape.Count() < 3)
		{
			Print("GZ_PoplarForest: the shape needs at least three points", LogLevel.WARNING);
			return;
		}

		BaseWorld world = api.GetWorld();
		if (!world)
			return;

		if (newSeed)
			SetSeed();

		m_RandomGenerator.SetSeed(m_iSeed);

		array<float> polygon = {};
		vector first = shape[0];
		float minX = first[0];
		float maxX = first[0];
		float minZ = first[2];
		float maxZ = first[2];
		foreach (vector point : shape)
		{
			polygon.Insert(point[0]);
			polygon.Insert(point[2]);
			minX = Math.Min(minX, point[0]);
			maxX = Math.Max(maxX, point[0]);
			minZ = Math.Min(minZ, point[2]);
			maxZ = Math.Max(maxZ, point[2]);
		}

		m_aNoise = {};
		for (int n = 0; n < NOISE_CELLS * NOISE_CELLS; n++)
		{
			m_aNoise.Insert(m_RandomGenerator.RandFloat01());
		}

		m_aX = {};
		m_aZ = {};
		m_aRoom = {};
		m_mCells = new map<int, ref array<int>>();
		m_fCell = m_fSpacing * 2; // the largest room a trunk can want

		// the old trees go first, or 'avoid objects' would keep the new ones away from their trunks
		IEntitySource source = api.EntityToSource(this);
		api.BeginEditSequence(source);
		DeleteAllChildren();

		// 1. scatter the trunks
		// look for obstacles over the whole shape, the generator's own bounds need not cover it
		SetAvoidOptions();
		s_ObstacleDetector.RefreshObstaclesByAABB(Vector(minX, -1000, minZ), Vector(maxX, 1000, maxZ));

		int attempts = Math.Min((maxX - minX) * (maxZ - minZ) / (m_fSpacing * m_fSpacing) * 30, MAX_ATTEMPTS);
		array<vector> spots = {};
		vector spot;
		for (int attempt = 0; attempt < attempts && spots.Count() < m_iMaxTrees; attempt++)
		{
			float x = Math.Lerp(minX, maxX, m_RandomGenerator.RandFloat01());
			float z = Math.Lerp(minZ, maxZ, m_RandomGenerator.RandFloat01());
			if (!Math2D.IsPointInPolygon(polygon, x, z))
				continue;

			float patch = Noise(x - minX, z - minZ, m_fPatchSize);
			float room = m_fSpacing * Math.Pow(2, m_fVariation * (2 * patch - 1));
			if (!HasRoom(x - minX, z - minZ, room) || !Ground(world, x, z, spot))
				continue;

			AddTrunk(x - minX, z - minZ, room);
			spots.Insert(spot);
		}

		// 2. and 3. crowding decides the model
		array<float> crowding = {};
		array<int> bandCount = { 0, 0, 0 };
		array<float> bandStem = { 0, 0, 0 };
		int trees = 0;
		foreach (int i, vector position : spots)
		{
			float crowd = Crowding(i);
			crowding.Insert(crowd);

			float stem = Math.Lerp(m_fStemOpen, m_fStemDense, crowd) + (m_RandomGenerator.RandFloat01() - 0.5) * 0.06;
			// neighbouring trees are of similar size: the height comes from its own, wider noise
			float preferred = Math.Lerp(m_fMinHeight, m_fMaxHeight, Noise(m_aX[i] + 517, m_aZ[i] + 131, m_fPatchSize * 1.7));
			int model = PickTree(stem, preferred);
			if (model < 0)
				continue;

			vector planted = position;
			planted[1] = planted[1] - m_fSink;
			ResourceName prefab = TREE_GUIDS[model] + TREE_DIR + TREE_NAMES[model] + ".et";
			float pitch = (m_RandomGenerator.RandFloat01() - 0.5) * 2 * m_fLean;
			float roll = (m_RandomGenerator.RandFloat01() - 0.5) * 2 * m_fLean;
			if (!Spawn(api, source, prefab, planted, pitch, roll))
				continue;

			int band = Math.Min(Math.Floor(crowd * 3), 2);
			bandCount[band] = bandCount[band] + 1;
			bandStem[band] = bandStem[band] + TREE_STEMS[model];
			trees++;
		}

		// hazel undergrowth, thicker where light reaches the ground
		int bushes = 0;
		foreach (int t, float shade : crowding)
		{
			float expected = m_fBushesPerTree * (1.5 - shade);
			while (expected > 0)
			{
				if (expected < 1 && m_RandomGenerator.RandFloat01() > expected)
					break;

				expected -= 1;
				float turn = m_RandomGenerator.RandFloat01() * Math.PI * 2;
				float away = m_aRoom[t] * (0.3 + 0.3 * m_RandomGenerator.RandFloat01());
				float bx = minX + m_aX[t] + Math.Cos(turn) * away;
				float bz = minZ + m_aZ[t] + Math.Sin(turn) * away;
				if (!Math2D.IsPointInPolygon(polygon, bx, bz) || !Ground(world, bx, bz, spot))
					continue;

				int variant = m_RandomGenerator.RandInt(0, BUSHES.Count());
				if (Spawn(api, source, BUSHES[variant], spot, 0, 0))
					bushes++;
			}
		}

		api.EndEditSequence(source);
		ClearObstacles();

		if (m_bPrintStats)
		{
			float hectares = SCR_Math2D.GetPolygonArea(polygon) / 10000;
			PrintFormat("GZ_PoplarForest: %1 trees and %2 bushes on %3 ha", trees, bushes, hectares, level: LogLevel.NORMAL);
			array<string> bandNames = { "free standing", "medium", "crowded" };
			foreach (int b, string bandName : bandNames)
			{
				if (bandCount[b] > 0)
					PrintFormat("GZ_PoplarForest:   %1: %2 trees, average bare stem %3 of the height", bandName, bandCount[b], bandStem[b] / bandCount[b], level: LogLevel.NORMAL);
			}
		}

		m_aX = null;
		m_aZ = null;
		m_aRoom = null;
		m_mCells = null;
		m_aNoise = null;
	}

#endif // WORKBENCH
}
