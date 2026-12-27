[EntityEditorProps(category: "GameScripted/Generators", description: "Ditch margin generator: green strip, rows of poplar and willow with gaps, trampled spots with crossings and small field inlets along a ditch or canal", dynamicBox: true, visible: false)]
class GZ_DitchMarginGeneratorEntityClass : GZ_StreamGeneratorBaseEntityClass
{
}

//! One cross-section of the ditch
class GZ_DitchStation
{
	vector m_vCentre;		// on the line, height = ground there (world)
	vector m_vFlow;			// flat direction of the line
	vector m_vRight;
	float m_fAlong;
	float m_fRight;			// from the line to the top of the bank
	float m_fLeft;
	bool m_bTrampled;		// people and animals get to the water here: nothing grows
	bool m_bCrossing;		// middle of a trampled spot
}

//! Place this entity as a child of the line of a ditch or canal, or of a line drawn along one. Changes no ground.
//! - a green strip of wet-ground plants beside the water, in colonies of one species
//! - rows of poplars or willows on one bank, broken by gaps, the side changes along the way
//! - trampled bare spots with a way across
//! - field inlets: a few stones where water is let out into the field
//! With Preview Only ticked it only draws: green = strip, brown = tree row, white = crossing, blue = field inlet.
class GZ_DitchMarginGeneratorEntity : GZ_StreamGeneratorBaseEntity
{
	[Attribute(defvalue: "1.6", uiwidget: UIWidgets.Slider, desc: "Width of the ditch from bank to bank. If the ground itself has banks, those are measured and count instead [m]", params: "0.4 8 0.1", category: "Ditch")]
	protected float m_fDitchWidth;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Width of the green strip on each bank [m]", params: "0.3 5 0.1", category: "Ditch")]
	protected float m_fStripWidth;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of low plants in the strip", params: "0 3 0.05", category: "Amounts")]
	protected float m_fStripAmount;

	[Attribute(defvalue: "0.15", uiwidget: UIWidgets.Slider, desc: "Amount of reeds, in few dense patches", params: "0 1 0.05", category: "Amounts")]
	protected float m_fReedAmount;

	[Attribute(defvalue: "0.5", uiwidget: UIWidgets.Slider, desc: "Share of the ditch that has a row of trees", params: "0 1 0.05", category: "Trees")]
	protected float m_fTreeShare;

	[Attribute("0", UIWidgets.ComboBox, "Bank the trees stand on, looking along the line", "", { ParamEnum("Changes along the way", "0"), ParamEnum("Right", "1"), ParamEnum("Left", "2"), ParamEnum("Both", "3") }, category: "Trees")]
	protected int m_iTreeSide;

	[Attribute(defvalue: "0.35", uiwidget: UIWidgets.Slider, desc: "Share of the rows that are willow, the others are poplar", params: "0 1 0.05", category: "Trees")]
	protected float m_fWillowShare;

	[Attribute(defvalue: "2.6", uiwidget: UIWidgets.Slider, desc: "Distance of the trees in a row [m]", params: "1 12 0.1", category: "Trees")]
	protected float m_fTreeSpacing;

	[Attribute(defvalue: "60", uiwidget: UIWidgets.Slider, desc: "Average distance of trampled spots, 0 = none [m]", params: "0 300 5", category: "Crossings")]
	protected float m_fCrossingSpacing;

	[Attribute(defvalue: "{6C2D0A1B5E7F0101}Prefabs/Structures/Irrigation/River/GZ_PoleBridge_01.et", uiwidget: UIWidgets.ResourceNamePicker, desc: "Placed across the ditch at every second trampled spot. Empty = nothing", params: "et", category: "Crossings")]
	protected ResourceName m_sCrossing;

	[Attribute(defvalue: "2.6", uiwidget: UIWidgets.Slider, desc: "Widest ditch the crossing reaches over [m]", params: "0.5 10 0.1", category: "Crossings")]
	protected float m_fCrossingReach;

	[Attribute(defvalue: "45", uiwidget: UIWidgets.Slider, desc: "Average distance of field inlets, 0 = none [m]", params: "0 300 5", category: "Crossings")]
	protected float m_fInletSpacing;

	[Attribute(defvalue: "160", uiwidget: UIWidgets.SpinBox, desc: "Most plants and trees per 100 m of ditch", params: "0 1000 5", category: "Limits")]
	protected int m_iMaxPlants;

	[Attribute(defvalue: "30", uiwidget: UIWidgets.SpinBox, desc: "Most stones per 100 m of ditch", params: "0 300 5", category: "Limits")]
	protected int m_iMaxStones;

#ifdef WORKBENCH

	protected static const float STEP = 1;					//!< [m] distance of the cross-sections
	protected static const float PROBE = 0.25;
	protected static const float BANK_REACH = 4;			//!< [m] banks further away do not belong to the ditch
	protected static const float BANK_RISE = 0.15;			//!< [m] lower banks do not count
	protected static const float ROW_LENGTH = 34;			//!< [m] usual length of tree rows and gaps
	protected static const float TRAMPLED = 1.8;			//!< [m] a trampled spot reaches this far up and down the ditch

	protected static const ref array<string> GREENS = {
		"{8A2FC1E69D867DD2}Prefabs/Vegetation/Scrub/GZ_Scrub_Clover_01.et",
		"{407999C8692EA923}Prefabs/Vegetation/Scrub/GZ_Scrub_Dock_01.et",
		"{F10E2D0423AC5D19}Prefabs/Vegetation/Bush/Calamagrostis_epigejos/B_Calamagrostis_epigejos_1.et",
		"{3042375F6C45AF68}Prefabs/Vegetation/Plant/p_urtica_dioica_0s.et",
		"{4FF419BB8794F0AE}Prefabs/Vegetation/Plant/c_achillea_millefolium_01.et"
	};

	protected static const ref array<string> REEDS = {
		"{077C695F02F4312C}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_phragmites_australis_1.et",
		"{516D7C7E2AB8D436}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_phragmites_australis_1b.et"
	};

	protected static const ref array<string> POPLARS = {
		"{672501BCA5FA0D92}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_7m_Stem45.et",
		"{886DB51B503808E8}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_8m_Stem50.et",
		"{4AE46BE339FFB27A}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_9m.et",
		"{3E7F6BA16AE171A1}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_9m_Stem35.et",
		"{668A030ADF0AF900}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_12m.et",
		"{833C99EF1779C135}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_12m_Stem55.et",
		"{519CFBB88027AD98}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_14m_Stem60.et",
		"{06326C2BFA2D9D05}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_Pollard.et",
		"{35328705A2E1A620}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_Forked.et",
		"{B13A31380E72EE15}Prefabs/Vegetation/Tree/GZ_Poplar/GZ_Poplar_6m_Bent.et"
	};

	protected static const ref array<string> WILLOWS = {
		"{6C788B70DF94793B}Prefabs/Vegetation/Tree/t_salix_fragilis/t_salix_fragilis_2s.et",
		"{1B72E3F82B36964B}Prefabs/Vegetation/Tree/t_salix_fragilis/t_salix_fragilis_3s.et",
		"{BA785041AC632123}Prefabs/Vegetation/Bush/b_salix_cinerea_1.et"
	};

	protected static const ref array<string> STONES = {
		"{40EC15DE74D94C83}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_A_Sandstone.et",
		"{E4E09FF6D45D0C28}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab_Sandstone.et",
		"{F37C32578236F7E4}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk_Sandstone.et"
	};

	protected ref array<ref GZ_DitchStation> m_aStations;
	protected int m_iCrossings;

	//------------------------------------------------------------------------------------------------
	protected override string Label()
	{
		return "GZ ditch margin";
	}

	//------------------------------------------------------------------------------------------------
	protected override bool Measure(WorldEditorAPI api)
	{
		m_aStations = {};
		ShapeEntity shape = ShapeEntity.Cast(api.SourceToEntity(m_ParentShapeSource));
		if (!shape)
			return false;

		array<vector> path = WorldCurve(shape);
		if (path.Count() < 2)
		{
			path = {};
			shape.GetPointsPositions(path);
			for (int p = 0; p < path.Count(); p++)
			{
				path[p] = shape.CoordToParent(path[p]);
			}
		}

		// a click beside the ground can put a point kilometres away
		float ground;
		foreach (vector point : path)
		{
			if (!api.TryGetTerrainSurfaceY(point[0], point[2], ground))
			{
				PrintFormat("%1: the line leaves the terrain at %2, nothing was placed. Move or delete that point", Label(), point, level: LogLevel.WARNING);
				return false;
			}
		}

		BaseWorld world = api.GetWorld();
		float along;
		float next;
		for (int i = 1; i < path.Count(); i++)
		{
			vector part = path[i] - path[i - 1];
			part[1] = 0;
			float length = part.Length();
			if (length < 0.001)
				continue;

			while (next <= along + length)
			{
				GZ_DitchStation station = new GZ_DitchStation();
				station.m_fAlong = next;
				station.m_vFlow = part * (1 / length);
				station.m_vRight = Vector(station.m_vFlow[2], 0, -station.m_vFlow[0]);
				vector centre = path[i - 1] + part * ((next - along) / length);
				centre[1] = world.GetSurfaceY(centre[0], centre[2]);
				station.m_vCentre = centre;
				station.m_fRight = BankTop(world, station, 1);
				station.m_fLeft = BankTop(world, station, -1);
				m_aStations.Insert(station);
				next += STEP;
			}

			along += length;
		}

		if (m_aStations.Count() < 5)
		{
			PrintFormat("%1: the line is too short", Label(), level: LogLevel.WARNING);
			return false;
		}

		FindCrossings();
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! \return metres from the line to where the ground stops rising
	protected float BankTop(BaseWorld world, notnull GZ_DitchStation station, int side)
	{
		float usual = 0.5 * m_fDitchWidth;
		float before = station.m_vCentre[1];
		for (float aside = PROBE; aside <= BANK_REACH; aside += PROBE)
		{
			vector place = station.m_vCentre + station.m_vRight * (side * aside);
			float height = world.GetSurfaceY(place[0], place[2]);
			if (height - before < 0.02 && before - station.m_vCentre[1] >= BANK_RISE)
				return Math.Max(aside - PROBE, 0.3);

			// flat beside the line: the ditch is a model or not dug yet
			if (aside >= 1 && height - station.m_vCentre[1] < 0.05)
				return usual;

			before = height;
		}

		return usual;
	}

	//------------------------------------------------------------------------------------------------
	protected void FindCrossings()
	{
		if (m_fCrossingSpacing <= 0)
			return;

		int number;
		float next = m_fCrossingSpacing * Math.Lerp(0.3, 0.9, Hash(0, 40));
		int last = m_aStations.Count() - 1;
		while (next < m_aStations[last].m_fAlong - 3)
		{
			int middle = Math.ClampInt(Math.Round(next / STEP), 0, last);
			m_aStations[middle].m_bCrossing = number % 2 == 0;
			int reach = Math.Ceil(TRAMPLED * Math.Lerp(0.6, 1.3, Hash(number, 41)) / STEP);
			for (int i = Math.Max(middle - reach, 0); i <= Math.Min(middle + reach, last); i++)
			{
				m_aStations[i].m_bTrampled = true;
			}

			number++;
			next += m_fCrossingSpacing * Math.Lerp(0.6, 1.4, Hash(number, 40));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \return true if a row of trees stands on this bank here
	protected bool HasRow(notnull GZ_DitchStation station, int side)
	{
		if (m_iTreeSide == 1 && side < 0)
			return false;

		if (m_iTreeSide == 2 && side > 0)
			return false;

		if (m_iTreeSide == 0)
		{
			int own = 1;
			if (Hash(Math.Floor(station.m_fAlong / (2.5 * ROW_LENGTH)), 60) < 0.5)
				own = -1;

			if (own != side)
				return false;
		}

		// the noise is densest around 0.5, so the share is stretched to reach both ends
		return Colony(station.m_fAlong, side, 61, ROW_LENGTH) < Math.Lerp(-0.01, 1.01, m_fTreeShare);
	}

	//------------------------------------------------------------------------------------------------
	protected float Edge(notnull GZ_DitchStation station, int side)
	{
		if (side > 0)
			return station.m_fRight;

		return station.m_fLeft;
	}

	//------------------------------------------------------------------------------------------------
	protected vector OnGround(notnull GZ_DitchStation station, float aside, float up = 0)
	{
		vector place = station.m_vCentre + station.m_vRight * aside;
		place[1] = GetWorld().GetSurfaceY(place[0], place[2]) + up;
		return place;
	}

	//------------------------------------------------------------------------------------------------
	protected override void DrawPreview()
	{
		int green = ARGB(255, 60, 220, 60);
		int brown = ARGB(255, 170, 100, 40);
		int white = ARGB(255, 255, 255, 255);
		for (int i = 1, count = m_aStations.Count(); i < count; i++)
		{
			GZ_DitchStation from = m_aStations[i - 1];
			GZ_DitchStation to = m_aStations[i];
			for (int side = -1; side <= 1; side += 2)
			{
				if (!to.m_bTrampled)
				{
					m_PreviewShapes.AddLine(OnGround(from, side * Edge(from, side), 0.15), OnGround(to, side * Edge(to, side), 0.15), green);
					m_PreviewShapes.AddLine(OnGround(from, side * (Edge(from, side) + m_fStripWidth), 0.15), OnGround(to, side * (Edge(to, side) + m_fStripWidth), 0.15), green);
					if (HasRow(to, side))
						m_PreviewShapes.AddLine(OnGround(from, side * (Edge(from, side) + 0.8), 0.4), OnGround(to, side * (Edge(to, side) + 0.8), 0.4), brown);
				}
			}

			if (to.m_bCrossing)
				m_PreviewShapes.AddLine(OnGround(to, -to.m_fLeft - 0.6, 0.5), OnGround(to, to.m_fRight + 0.6, 0.5), white);
		}

		array<int> places = {};
		array<int> sides = {};
		Inlets(places, sides);
		foreach (int n, int index : places)
		{
			GZ_DitchStation inlet = m_aStations[index];
			m_PreviewShapes.AddArrow(OnGround(inlet, sides[n] * Edge(inlet, sides[n]), 0.3), OnGround(inlet, sides[n] * (Edge(inlet, sides[n]) + 2), 0.3), 0.5, ARGB(255, 40, 120, 255));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Inlets(notnull array<int> places, notnull array<int> sides)
	{
		if (m_fInletSpacing <= 0)
			return;

		int number;
		float next = m_fInletSpacing * Math.Lerp(0.2, 0.8, Hash(0, 42));
		while (next < m_aStations[m_aStations.Count() - 1].m_fAlong)
		{
			int index = Math.ClampInt(Math.Round(next / STEP), 0, m_aStations.Count() - 1);
			if (!m_aStations[index].m_bTrampled)
			{
				places.Insert(index);
				if (Hash(number, 43) < 0.5)
					sides.Insert(-1);
				else
					sides.Insert(1);
			}

			number++;
			next += m_fInletSpacing * Math.Lerp(0.6, 1.4, Hash(number, 42));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected override void Report()
	{
		int rows;
		int crossings;
		int trampled;
		float width;
		foreach (GZ_DitchStation station : m_aStations)
		{
			width += station.m_fLeft + station.m_fRight;
			if (station.m_bCrossing)
				crossings++;

			if (station.m_bTrampled)
				trampled++;

			if (HasRow(station, 1) || HasRow(station, -1))
				rows++;
		}

		PrintFormat("GZ ditch margin: %1 m of ditch, on average %2 m wide; trees along %3 m, %4 m trampled, %5 places for a crossing", m_aStations[m_aStations.Count() - 1].m_fAlong, width / m_aStations.Count(), rows * STEP, trampled * STEP, crossings, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected override void Dress(WorldEditorAPI api)
	{
		IEntitySource source = api.EntityToSource(this);
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed);
		m_mBoundsMin = new map<string, vector>();
		m_mBoundsMax = new map<string, vector>();
		m_iStones = 0;
		m_iPlants = 0;
		m_iCrossings = 0;
		float hundreds = m_aStations[m_aStations.Count() - 1].m_fAlong * 0.01;
		m_iStonesAllowed = Math.Ceil(m_iMaxStones * hundreds);
		m_iPlantsAllowed = Math.Ceil(m_iMaxPlants * hundreds);

		vector from = m_aStations[0].m_vCentre;
		vector to = from;
		foreach (GZ_DitchStation corner : m_aStations)
		{
			for (int axis = 0; axis < 3; axis++)
			{
				from[axis] = Math.Min(from[axis], corner.m_vCentre[axis]);
				to[axis] = Math.Max(to[axis], corner.m_vCentre[axis]);
			}
		}

		api.BeginEditSequence(source);
		DeleteAllChildren();
		SetupObstacles(from, to, false); // canals carry river water, their banks are what this is for

		foreach (GZ_DitchStation cross : m_aStations)
		{
			if (cross.m_bCrossing)
				PlaceCrossing(api, source, random, cross);
		}

		// the trees first: they matter most if the limit is reached
		PlaceRow(api, source, random, 1);
		PlaceRow(api, source, random, -1);
		array<int> order = {};
		for (int i = 0; i < m_aStations.Count(); i++)
		{
			order.Insert(i);
		}

		for (int j = order.Count() - 1; j > 0; j--)
		{
			int other = random.RandInt(0, j + 1);
			int keep = order[j];
			order[j] = order[other];
			order[other] = keep;
		}

		foreach (int index : order)
		{
			GZ_DitchStation station = m_aStations[index];
			if (station.m_bTrampled)
				continue;

			PlaceStrip(api, source, random, station, 1);
			PlaceStrip(api, source, random, station, -1);
		}

		array<int> places = {};
		array<int> sides = {};
		Inlets(places, sides);
		foreach (int n, int inlet : places)
		{
			PlaceInlet(api, source, random, m_aStations[inlet], sides[n]);
		}

		api.EndEditSequence(source);
		m_Obstacles = null;
		PrintFormat("GZ ditch margin: placed %1 plants and trees (limit %2), %3 stones (limit %4), %5 crossings", m_iPlants, m_iPlantsAllowed, m_iStones, m_iStonesAllowed, m_iCrossings, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected bool PlacePlant(WorldEditorAPI api, IEntitySource source, RandomGenerator random, string prefab, vector position, float scale)
	{
		if (m_iPlants >= m_iPlantsAllowed)
			return false;

		position[1] = api.GetWorld().GetSurfaceY(position[0], position[2]);
		if (m_Obstacles.HasObstacle(position + vector.Up * 0.6))
			return false;

		if (!Spawn(api, source, prefab, position, random.RandFloatXY(0, 360), scale))
			return false;

		m_iPlants++;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Low plants of one species per colony, thickest at the water; reeds in few dense patches in the ditch itself
	protected void PlaceStrip(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_DitchStation station, int side)
	{
		float edge = Edge(station, side);
		if (Colony(station.m_fAlong, side, 63) < m_fReedAmount * 0.6)
		{
			int stems = Chance(random, 0.9);
			for (int r = 0; r < stems; r++)
			{
				PlacePlant(api, source, random, Pick(random, REEDS), station.m_vCentre + station.m_vRight * (side * edge * random.RandFloatXY(0.5, 1)) + station.m_vFlow * random.RandFloatXY(-0.5, 0.5), random.RandFloatXY(0.6, 0.95));
			}

			return;
		}

		float thick = Colony(station.m_fAlong, side, 62, 9);
		int species = Math.ClampInt(Math.Floor(Hash(Math.Floor(station.m_fAlong / COLONY_SIZE), 64 + side) * GREENS.Count()), 0, GREENS.Count() - 1);
		int count = Chance(random, 1.1 * m_fStripAmount * thick);
		for (int i = 0; i < count; i++)
		{
			float dice = random.RandFloat01();
			vector position = station.m_vCentre + station.m_vRight * (side * (edge + dice * dice * m_fStripWidth)) + station.m_vFlow * random.RandFloatXY(-0.5, 0.5);
			PlacePlant(api, source, random, GREENS[species], position, random.RandFloatXY(0.6, 1) * Math.Lerp(1, 0.75, dice));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A planted row: even distances, now and then one is missing, a row has one kind of tree
	protected void PlaceRow(WorldEditorAPI api, IEntitySource source, RandomGenerator random, int side)
	{
		float next = random.RandFloat01() * m_fTreeSpacing;
		foreach (GZ_DitchStation station : m_aStations)
		{
			if (station.m_fAlong < next)
				continue;

			next = station.m_fAlong + m_fTreeSpacing * random.RandFloatXY(0.85, 1.2);
			if (station.m_bTrampled || !HasRow(station, side) || random.RandFloat01() < 0.12)
				continue;

			array<string> kind = POPLARS;
			float smallest = 0.85;
			if (Hash(Math.Floor(station.m_fAlong / (1.5 * ROW_LENGTH)), 65 + side) < m_fWillowShare)
			{
				kind = WILLOWS;
				smallest = 0.6;
				next += 0.8 * m_fTreeSpacing; // broader crowns
			}

			vector position = station.m_vCentre + station.m_vRight * (side * (Edge(station, side) + random.RandFloatXY(0.6, 1)));
			PlacePlant(api, source, random, Pick(random, kind), position, random.RandFloatXY(smallest, smallest + 0.25));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Lies on both banks, level with their middle
	protected void PlaceCrossing(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_DitchStation station)
	{
		if (m_sCrossing.IsEmpty() || station.m_fLeft + station.m_fRight > m_fCrossingReach)
			return;

		vector right = OnGround(station, station.m_fRight + 0.25);
		vector left = OnGround(station, -station.m_fLeft - 0.25);
		vector middle = 0.5 * (right + left);
		if (m_Obstacles.HasObstacle(middle + vector.Up * 1.2))
			return;

		// +Z of the crossing points over the ditch
		vector over = right - left;
		float pitch = -Math.Atan2(over[1], vector.DistanceXZ(right, left)) * Math.RAD2DEG;
		if (Math.AbsFloat(pitch) > 15)
			return;

		if (Spawn(api, source, m_sCrossing, middle, station.m_vRight.ToYaw() + random.RandFloatXY(-6, 6), 1, pitch))
			m_iCrossings++;
	}

	//------------------------------------------------------------------------------------------------
	//! Stones that hold the edge where the farmer lets water into the field
	protected void PlaceInlet(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_DitchStation station, int side)
	{
		int count = random.RandInt(4, 8);
		for (int i = 0; i < count; i++)
		{
			// two short lines with a gap between them
			float along = random.RandFloatXY(0.25, 0.45);
			if (i % 2 == 0)
				along = -along;

			vector position = station.m_vCentre + station.m_vRight * (side * (Edge(station, side) + random.RandFloatXY(-0.1, 0.8))) + station.m_vFlow * along;
			SpawnStone(api, source, random, Pick(random, STONES), position, random.RandFloatXY(0.18, 0.38), random.RandFloatXY(0.2, 0.4));
		}
	}

#endif // WORKBENCH
}
