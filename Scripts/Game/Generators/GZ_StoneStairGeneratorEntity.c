[EntityEditorProps(category: "GameScripted/Generators", description: "Stone stair generator: rows of stones across a spline/polyline, spaced by how fast the terrain climbs", dynamicBox: true, visible: false)]
class GZ_StoneStairGeneratorEntityClass : SCR_LineGeneratorBaseEntityClass
{
}

//! Place this entity as a child of a SplineShapeEntity or PolylineShapeEntity, like a road or wall generator.
//! A new row of stones is laid every time the terrain along the line has climbed m_fStepRise.
//! Stones are spawned as normal child entities with their own collision, so characters walk on them.
class GZ_StoneStairGeneratorEntity : SCR_LineGeneratorBaseEntity
{
	[Attribute(defvalue: "0", desc: "Tick to place the stones again (the box clears itself)", category: "Stairs")]
	protected bool m_bRegenerate; //!< used as a button, never saved to the layer

	[Attribute(defvalue: "2", uiwidget: UIWidgets.Slider, desc: "Width of the stair [m]", params: "0.6 8 0.1", category: "Stairs")]
	protected float m_fWidth;

	[Attribute(defvalue: "1", desc: "Build level earth steps behind each row; off = stones only, following the ground", category: "Steps")]
	protected bool m_bSteps;

	[Attribute(defvalue: "0.03", uiwidget: UIWidgets.Slider, desc: "How far the treads sit above the evened-out ground [m]; more hides bumps, less hugs the terrain", params: "-0.05 0.15 0.005", category: "Steps")]
	protected float m_fStepLift;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Tread level taken from: 0 = the middle of the ground across the path, 1 = its highest side, so the ground cannot cover tread and stones (taller front on the low side)", params: "0 1 0.05", category: "Steps")]
	protected float m_fTreadHeight;

	[Attribute(defvalue: "1", desc: "Earth sloping down to the ground at both sides of every step", category: "Steps")]
	protected bool m_bSideSlopes;

	[Attribute(defvalue: "30", uiwidget: UIWidgets.Slider, desc: "Rows stop where the ground climbs more steeply than this to the left or right of the line [deg]; 90 = always full width", params: "5 90 1", category: "Stairs")]
	protected float m_fMaxSideSlope;

	[Attribute(defvalue: "0.17", uiwidget: UIWidgets.Slider, desc: "Terrain climb [m] after which the next row is laid", params: "0.08 0.4 0.01", category: "Stairs")]
	protected float m_fStepRise;

	[Attribute(defvalue: "0.36", uiwidget: UIWidgets.Slider, desc: "Closest rows may come to each other [m] (steep ground)", params: "0.2 1 0.01", category: "Stairs")]
	protected float m_fMinRun;

	[Attribute(defvalue: "0.9", uiwidget: UIWidgets.Slider, desc: "Farthest rows may be apart [m] (flat ground)", params: "0.3 4 0.05", category: "Stairs")]
	protected float m_fMaxRun;

	[Attribute(defvalue: "0.02", uiwidget: UIWidgets.Slider, desc: "Average gap between stones in a row [m]; negative lets them touch", params: "-0.05 0.15 0.005", category: "Stones")]
	protected float m_fGap;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Stone scale", params: "0.15 2 0.05", category: "Stones")]
	protected float m_fStoneScale;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Randomness of position, turn, tilt and size. 0 = tidy", params: "0 2 0.05", category: "Stones")]
	protected float m_fJitter;

	[Attribute(defvalue: "0.015", uiwidget: UIWidgets.Slider, desc: "Stone height [m]: positive pushes them down, negative lifts them", params: "-0.3 0.3 0.005", category: "Stones")]
	protected float m_fSink;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Stone forward/back [m]: positive moves them out towards the front of the step, negative back into it", params: "-0.3 0.3 0.005", category: "Stones")]
	protected float m_fStoneForward;

	[Attribute(defvalue: "0.04", uiwidget: UIWidgets.Slider, desc: "Each stone strays forward or back by up to this much [m]; 0 = a straight row", params: "0 0.25 0.005", category: "Stones")]
	protected float m_fForwardJitter;

	[Attribute(defvalue: "0.02", uiwidget: UIWidgets.Slider, desc: "Each gap between stones varies by up to this much either way [m]", params: "0 0.2 0.005", category: "Stones")]
	protected float m_fGapRandom;

	[Attribute(defvalue: "0.7", uiwidget: UIWidgets.Slider, desc: "0 = every stone follows the ground under it, 1 = a row keeps one level where the ground allows", params: "0 1 0.05", category: "Stones")]
	protected float m_fRowLevel;

	[Attribute(defvalue: "70", uiwidget: UIWidgets.Slider, desc: "Share of tan stones (relative)", params: "0 100 1", category: "Colour")]
	protected float m_fTanShare;

	[Attribute(defvalue: "18", uiwidget: UIWidgets.Slider, desc: "Share of grey stones (relative)", params: "0 100 1", category: "Colour")]
	protected float m_fGreyShare;

	[Attribute(defvalue: "12", uiwidget: UIWidgets.Slider, desc: "Share of red stones (relative)", params: "0 100 1", category: "Colour")]
	protected float m_fRedShare;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Extra turn of every stone [deg]; 180 if their front faces uphill", params: "-180 180 5", category: "Advanced")]
	protected float m_fYawOffset;

	[Attribute(defvalue: "1", desc: "Rows face downhill even if the line was drawn from the top", category: "Advanced")]
	protected bool m_bAutoDirection;

#ifdef WORKBENCH

	protected static const string STONE_DIR = "Prefabs/Rocks/StairStones/";
	protected static const int STONE_COUNT = 8;
	protected static const float WALK_STEP = 0.02; //!< [m] sampling distance along the line
	protected static const float SIDE_STEP = 0.05; //!< [m] sampling distance across a row
	protected static const float SIDE_PROBE = 0.3; //!< [m] side slope is measured over this length, so single bumps do not count

	//! GUIDs of GZ_StairStone_01..08, then the _Grey and _Red variants, in that order
	protected static const ref array<string> STONE_GUIDS = {
		"{5A10000000000101}", "{5A10000000000201}", "{5A10000000000301}", "{5A10000000000401}",
		"{5A10000000000501}", "{5A10000000000601}", "{5A10000000000701}", "{5A10000000000801}",
		"{5A10000000000102}", "{5A10000000000202}", "{5A10000000000302}", "{5A10000000000402}",
		"{5A10000000000502}", "{5A10000000000602}", "{5A10000000000702}", "{5A10000000000802}",
		"{5A10000000000103}", "{5A10000000000203}", "{5A10000000000303}", "{5A10000000000403}",
		"{5A10000000000503}", "{5A10000000000603}", "{5A10000000000703}", "{5A10000000000803}"
	};

	//! width [m] across the row of stone 01..08 at scale 1 (see GZ_StairStones_report.json)
	protected static const ref array<float> STONE_WIDTHS = { 0.252, 0.262, 0.316, 0.339, 0.325, 0.287, 0.417, 0.414 };

	//! height above the pivot and depth along the stair of stone 01..08 at scale 1
	protected static const ref array<float> STONE_ABOVE = { 0.121, 0.127, 0.107, 0.139, 0.102, 0.16, 0.087, 0.13 };
	protected static const ref array<float> STONE_DEPTHS = { 0.273, 0.277, 0.326, 0.29, 0.279, 0.347, 0.266, 0.282 };

	protected static const string EARTH_DIR = "Prefabs/Rocks/StairStones/Earth/GZ_StairEarth_";
	protected static const float EARTH_WIDTH = 0.52;      //!< [m] spacing of the 0.56 m middle pieces
	protected static const float EARTH_SIDE_WIDTH = 0.7;  //!< [m] a side piece, sloping down outwards
	protected static const float EARTH_MAX_RUN = 1.0;     //!< [m] the pieces are 1.1 m deep: rows must not be farther apart
	protected static const float PROFILE_STEP = 0.05;     //!< [m] sampling of the evened-out height profile
	protected static const float PROFILE_SMOOTH = 0.5;    //!< [m] averaged this far up and down the line

	protected ref array<float> m_aProfile;
	protected ref array<vector> m_aPath;
	protected ref array<float> m_aPathDistance;

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeInitInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity)
	{
		super.OnShapeInitInternal(shapeEntitySrc, shapeEntity);
		GenerateStairs();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		super.OnShapeChangedInternal(shapeEntitySrc, shapeEntity, mins, maxes);
		GenerateStairs();
	}

	//------------------------------------------------------------------------------------------------
	protected override bool _WB_OnKeyChanged(BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (!super._WB_OnKeyChanged(src, key, ownerContainers, parent))
			return false;

		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring())
			return true;

		IEntitySource source = api.EntityToSource(this);
		if (key == "m_bRegenerate")
			source.ClearVariable("m_bRegenerate");

		BaseContainerTools.WriteToInstance(this, source);

		if (key == "coords")
			return true;

		if (m_ParentShapeSource)
			GenerateStairs();
		else
			Print("GZ_StoneStairGenerator: put me inside a spline or polyline first", LogLevel.WARNING);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Reads the parent line in world space and measures it on the ground plane
	protected bool ReadPath(WorldEditorAPI api)
	{
		ShapeEntity shape = ShapeEntity.Cast(api.SourceToEntity(m_ParentShapeSource));
		if (!shape)
			return false;

		array<vector> local = {};
		shape.GenerateTesselatedShape(local);
		if (local.Count() < 2)
			shape.GetPointsPositions(local);

		if (local.Count() < 2)
			return false;

		m_aPath = {};
		foreach (vector point : local)
		{
			m_aPath.Insert(shape.CoordToParent(point));
		}

		BaseWorld world = api.GetWorld();
		if (m_bAutoDirection || m_bSteps)
		{
			vector first = m_aPath[0];
			vector last = m_aPath[m_aPath.Count() - 1];
			if (world.GetSurfaceY(last[0], last[2]) < world.GetSurfaceY(first[0], first[2]))
			{
				array<vector> reversed = {};
				for (int i = m_aPath.Count() - 1; i >= 0; i--)
				{
					reversed.Insert(m_aPath[i]);
				}
				m_aPath = reversed;
			}
		}

		m_aPathDistance = { 0 };
		for (int i = 1; i < m_aPath.Count(); i++)
		{
			vector step = m_aPath[i] - m_aPath[i - 1];
			step[1] = 0;
			m_aPathDistance.Insert(m_aPathDistance[i - 1] + step.Length());
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! World position and flat direction at a distance along the path
	protected void SamplePath(float distance, out vector position, out vector direction)
	{
		int last = m_aPath.Count() - 1;
		int i = 1;
		while (i < last && m_aPathDistance[i] < distance)
		{
			i++;
		}

		float length = m_aPathDistance[i] - m_aPathDistance[i - 1];
		float t = 0;
		if (length > 0.0001)
			t = Math.Clamp((distance - m_aPathDistance[i - 1]) / length, 0, 1);

		position = m_aPath[i - 1] + (m_aPath[i] - m_aPath[i - 1]) * t;
		direction = m_aPath[i] - m_aPath[i - 1];
		direction[1] = 0;
		direction.Normalize();
	}

	//------------------------------------------------------------------------------------------------
	//! One height per distance along the line: middle of the ground across the path, smoothed, never going down.
	//! Bumps and side tilt drop out, so the steps come out level and evenly spaced.
	protected void BuildProfile(BaseWorld world)
	{
		float total = m_aPathDistance[m_aPathDistance.Count() - 1];
		int samples = Math.Ceil((total + EARTH_MAX_RUN + PROFILE_SMOOTH) / PROFILE_STEP) + 1;

		array<float> raw = {};
		vector centre, direction;
		for (int i = 0; i < samples; i++)
		{
			SamplePath(Math.Min(i * PROFILE_STEP, total), centre, direction);
			vector side = Vector(direction[2], 0, -direction[0]);

			array<float> across = {};
			for (int k = -2; k <= 2; k++)
			{
				vector position = centre + side * (k * 0.15 * m_fWidth);
				across.Insert(world.GetSurfaceY(position[0], position[2]));
			}

			across.Sort();
			float height = across[2];
			if (m_fTreadHeight > 0)
			{
				// the highest ground the row can reach, banks that narrow the row left out
				vector rightEdge = centre + side * SideReach(world, centre, side);
				vector leftEdge = centre - side * SideReach(world, centre, side * -1);
				float highestSide = Math.Max(world.GetSurfaceY(rightEdge[0], rightEdge[2]), world.GetSurfaceY(leftEdge[0], leftEdge[2]));
				height = Math.Lerp(height, Math.Max(across[4], highestSide), m_fTreadHeight);
			}

			raw.Insert(height);
		}

		int window = Math.Ceil(PROFILE_SMOOTH / PROFILE_STEP);
		m_aProfile = {};
		float highest = -float.MAX;
		for (int i2 = 0; i2 < samples; i2++)
		{
			float sum = 0;
			for (int j = -window; j <= window; j++)
			{
				int index = i2 + j;
				if (index < 0)
					index = 0;

				if (index >= samples)
					index = samples - 1;

				sum += raw[index];
			}

			highest = Math.Max(highest, sum / (2 * window + 1));
			m_aProfile.Insert(highest);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected float ProfileHeight(float distance)
	{
		float at = Math.Max(distance, 0) / PROFILE_STEP;
		int i = Math.Floor(at);
		int last = m_aProfile.Count() - 1;
		if (i >= last)
			return m_aProfile[last];

		return Math.Lerp(m_aProfile[i], m_aProfile[i + 1], at - i);
	}

	//------------------------------------------------------------------------------------------------
	//! Distances along the path at which rows are laid
	protected void FindRows(BaseWorld world, notnull array<float> rows)
	{
		float total = m_aPathDistance[m_aPathDistance.Count() - 1];
		vector position, direction;
		float distance = 0;

		float maxRun = m_fMaxRun;
		if (m_bSteps)
			maxRun = Math.Min(m_fMaxRun, EARTH_MAX_RUN);

		while (distance <= total)
		{
			rows.Insert(distance);

			SamplePath(distance, position, direction);
			float height = world.GetSurfaceY(position[0], position[2]);
			if (m_bSteps)
				height = ProfileHeight(distance);

			float next = distance + m_fMinRun;
			while (next < distance + maxRun && next <= total)
			{
				SamplePath(next, position, direction);
				float nextHeight = world.GetSurfaceY(position[0], position[2]);
				if (m_bSteps)
					nextHeight = ProfileHeight(next);

				if (Math.AbsFloat(nextHeight - height) >= m_fStepRise)
					break;

				next += WALK_STEP;
			}

			distance = next;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! How far a row may reach from the line towards one side: up to half the width, less where a bank rises
	protected float SideReach(BaseWorld world, vector centre, vector outward)
	{
		float halfWidth = m_fWidth * 0.5;
		if (m_fMaxSideSlope >= 90)
			return halfWidth;

		float maxRise = Math.Tan(m_fMaxSideSlope * Math.DEG2RAD) * SIDE_PROBE;
		float reach = 0;
		while (reach < halfWidth)
		{
			vector probeStart = centre + outward * reach;
			vector probeEnd = centre + outward * (reach + SIDE_PROBE);
			if (world.GetSurfaceY(probeEnd[0], probeEnd[2]) - world.GetSurfaceY(probeStart[0], probeStart[2]) > maxRise)
				break;

			reach += SIDE_STEP;
		}

		// the bank begins partway along the probe: let the row reach to about its foot
		if (reach < halfWidth)
			reach += SIDE_PROBE * 0.4;

		return Math.Min(reach, halfWidth);
	}

	//------------------------------------------------------------------------------------------------
	//! Picks stones until the row is filled; returns stone indices and scales
	protected void FillRow(RandomGenerator random, float rowWidth, notnull array<int> stones, notnull array<float> scales, out float used)
	{
		used = 0;
		int previous = -1;
		while (true)
		{
			int stone = random.RandInt(0, STONE_COUNT);
			if (stone == previous)
				stone = (stone + 1 + random.RandInt(0, STONE_COUNT - 1)) % STONE_COUNT;

			float scale = m_fStoneScale * (1 + m_fJitter * (random.RandFloat01() - 0.5) * 0.25);
			float width = STONE_WIDTHS[stone] * scale;

			if (used + width > rowWidth)
			{
				// last place: take the stone whose width comes closest to what is left
				float left = rowWidth - used;
				float best = float.MAX;
				int bestStone = -1;
				for (int i = 0; i < STONE_COUNT; i++)
				{
					float miss = Math.AbsFloat(STONE_WIDTHS[i] * m_fStoneScale - left);
					if (i != previous && miss < best)
					{
						best = miss;
						bestStone = i;
					}
				}

				if (bestStone >= 0 && left > STONE_WIDTHS[0] * m_fStoneScale * 0.6)
				{
					stones.Insert(bestStone);
					scales.Insert(m_fStoneScale * Math.Clamp(left / (STONE_WIDTHS[bestStone] * m_fStoneScale), 0.8, 1.2));
					used += STONE_WIDTHS[bestStone] * scales[scales.Count() - 1];
				}

				return;
			}

			stones.Insert(stone);
			scales.Insert(scale);
			used += width + m_fGap;
			previous = stone;
		}
	}

	//------------------------------------------------------------------------------------------------
	protected ResourceName StonePrefab(RandomGenerator random, int stone)
	{
		float total = m_fTanShare + m_fGreyShare + m_fRedShare;
		float pick = random.RandFloat01() * total;
		int colour = 0;
		if (pick > m_fTanShare + m_fGreyShare)
			colour = 2;
		else if (pick > m_fTanShare)
			colour = 1;

		string suffix;
		if (colour == 1)
			suffix = "_Grey";
		else if (colour == 2)
			suffix = "_Red";

		return STONE_GUIDS[colour * STONE_COUNT + stone] + STONE_DIR + "GZ_StairStone_0" + (stone + 1) + suffix + ".et";
	}

	//------------------------------------------------------------------------------------------------
	//! kind 1 = middle, 2 = left side, 3 = right side (matches the prefab GUIDs)
	protected void PlaceEarth(WorldEditorAPI api, IEntitySource source, RandomGenerator random, int kind, vector position, float yaw)
	{
		string kindName = "Mid";
		int variants = 4;
		if (kind == 2)
			kindName = "Left";
		else if (kind == 3)
			kindName = "Right";

		if (kind != 1)
			variants = 2;

		int number = random.RandInt(0, variants) + 1;
		ResourceName prefab = "{5A1E000000000" + kind + "0" + number + "}" + EARTH_DIR + kindName + "_0" + number + ".et";

		IEntitySource entity = api.CreateEntity(prefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(position), vector.Zero);
		if (entity)
			api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", 0, yaw, 0));
	}

	//------------------------------------------------------------------------------------------------
	protected void GenerateStairs()
	{
		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring() || !api.AreGeneratorEventsEnabled() || !m_ParentShapeSource)
			return;

		if (!ReadPath(api))
			return;

		BaseWorld world = api.GetWorld();
		IEntitySource source = api.EntityToSource(this);
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed);

		if (m_bSteps)
			BuildProfile(world);

		array<float> rows = {};
		FindRows(world, rows);

		float ownYaw = GetYawPitchRoll()[0];
		int count;

		api.BeginEditSequence(source);
		DeleteAllChildren();

		vector centre, direction;
		foreach (int row, float distance : rows)
		{
			SamplePath(distance, centre, direction);
			vector side = Vector(direction[2], 0, -direction[0]);
			float rowHeight = world.GetSurfaceY(centre[0], centre[2]);

			// each side is measured on its own, so a bank on one side narrows the row from that side only
			float reachRight = SideReach(world, centre, side);
			float reachLeft = SideReach(world, centre, side * -1);

			array<int> stones = {};
			array<float> scales = {};
			float used;
			FillRow(random, reachLeft + reachRight, stones, scales, used);

			// one level for the whole tread: the ground height where the next row starts
			float level = 0;
			if (m_bSteps)
			{
				float nextDistance = distance + m_fMinRun;
				if (row + 1 < rows.Count())
					nextDistance = rows[row + 1];

				int parity = row % 2;                   // neighbouring treads never lie exactly flush
				level = ProfileHeight(nextDistance) + m_fStepLift + 0.002 * parity;

				float rowWidth = reachLeft + reachRight;
				float earthYaw = direction.ToYaw() - ownYaw;
				if (rowWidth > 0.2)
				{
					int pieces = Math.Max(1, Math.Ceil(rowWidth / EARTH_WIDTH));
					float spacing = rowWidth / pieces;
					for (int piece = 0; piece < pieces; piece++)
					{
						vector earth = centre + side * (-reachLeft + (piece + 0.5) * spacing);
						earth[1] = level;
						PlaceEarth(api, source, random, 1, earth, earthYaw);
					}

					if (m_bSideSlopes)
					{
						vector leftEnd = centre - side * (reachLeft + EARTH_SIDE_WIDTH * 0.5 - 0.03);
						vector rightEnd = centre + side * (reachRight + EARTH_SIDE_WIDTH * 0.5 - 0.03);
						leftEnd[1] = level - 0.002;
						rightEnd[1] = level - 0.002;
						PlaceEarth(api, source, random, 2, leftEnd, earthYaw);
						PlaceEarth(api, source, random, 3, rightEnd, earthYaw);
					}
				}
			}

			float offset = (reachRight - reachLeft - used) * 0.5;
			foreach (int i, int stone : stones)
			{
				float scale = scales[i];
				float width = STONE_WIDTHS[stone] * scale;

				float along = (random.RandFloat01() - 0.5) * 2 * m_fForwardJitter;
				vector position = centre + side * (offset + width * 0.5) + direction * along;
				offset += width + m_fGap + (random.RandFloat01() - 0.5) * 2 * m_fGapRandom;

				float ground = world.GetSurfaceY(position[0], position[2]);
				// keep the row level, but never leave a stone floating or drowned
				float height = Math.Clamp(Math.Lerp(ground, rowHeight, m_fRowLevel), ground - 0.025, ground + 0.01);
				position[1] = height - m_fSink + m_fJitter * (random.RandFloat01() - 0.5) * 0.02;

				float yaw = direction.ToYaw() + m_fYawOffset - ownYaw + m_fJitter * (random.RandFloat01() - 0.5) * 18;
				float pitch = m_fJitter * (random.RandFloat01() - 0.5) * 7;
				float roll = m_fJitter * (random.RandFloat01() - 0.5) * 7;

				if (m_bSteps)
				{
					// set into the slope just below the tread's edge
					position = position - direction * 0.037;
					// Row Level 1: all tops on the tread's line; 0: stones dip with the ground where it lies lower
					float line = Math.Lerp(Math.Min(level, ground + 0.03), level, m_fRowLevel);
					position[1] = line + 0.02 - STONE_ABOVE[stone] * scale - m_fSink + m_fJitter * (random.RandFloat01() - 0.5) * 0.01;
					pitch = pitch * 0.4;
					roll = roll * 0.4;
				}

				// forward is towards the front of the step, i.e. against the climbing direction
				position = position - direction * m_fStoneForward;

				IEntitySource entity = api.CreateEntity(StonePrefab(random, stone), string.Empty, m_iSourceLayerID, source, CoordToLocal(position), vector.Zero);
				if (!entity)
					continue;

				api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", pitch, yaw, roll));
				api.SetVariableValue(entity, null, "scale", scale.ToString());
				count++;
			}
		}

		api.EndEditSequence(source);
		PrintFormat("GZ_StoneStairGenerator: %1 stones in %2 rows", count, rows.Count(), level: LogLevel.NORMAL);
	}

#endif // WORKBENCH
}
