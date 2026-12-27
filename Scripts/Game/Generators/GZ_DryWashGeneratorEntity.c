[EntityEditorProps(category: "GameScripted/Generators", description: "Dry wash generator: gravel bed of a stream that only runs after rain, with braided channels, boulder bars, washed-up wood and scrub on the edges", dynamicBox: true, visible: false)]
class GZ_DryWashGeneratorEntityClass : GZ_StreamGeneratorBaseEntityClass
{
}

//! One cross-section of the wash
class GZ_WashStation
{
	vector m_vCentre;		// lowest place of the floor, on the ground (world)
	vector m_vFlow;			// flat direction the water would take
	vector m_vRight;		// flat, to the right looking downstream
	float m_fAlong;			// metres downstream from the upper end
	float m_fRight;			// floor width to the right of the centre
	float m_fLeft;
	float m_fBend;			// degrees per 10 m, positive turns right
}

//! Place this entity as a child of its own spline or polyline, drawn roughly along a gully. Which end is higher does not matter.
//! It looks for the lowest ground beside the line, measures how wide the floor is, and leaves the ground as it is.
//! - one to three shallow channels wind through the bed and stay almost free of stones
//! - between them stones in streaks, and boulders with smaller stones washed in behind and dry branches caught in front
//! - outside of bends: a line of bigger stones at the foot of the bank
//! - stones get smaller downstream; at the lower end the bed may spread into a fan where the ground is open
//! - scrub in colonies of one species along the edges, hardly any in the bed
//! With Preview Only ticked it only draws: orange = edge of the gravel bed (the guide for painting), cyan = channels, yellow = fan.
class GZ_DryWashGeneratorEntity : GZ_StreamGeneratorBaseEntity
{
	[Attribute(defvalue: "12", uiwidget: UIWidgets.Slider, desc: "The lowest ground is looked for this far to both sides of the line [m]", params: "0 40 1", category: "Bed")]
	protected float m_fSearchDistance;

	[Attribute(defvalue: "0.8", uiwidget: UIWidgets.Slider, desc: "How high a flood stands above the lowest ground: more = wider bed [m]", params: "0.2 3 0.05", category: "Bed")]
	protected float m_fFloodHeight;

	[Attribute(defvalue: "36", uiwidget: UIWidgets.Slider, desc: "Widest the bed gets, also on open ground [m]", params: "2 80 1", category: "Bed")]
	protected float m_fMaxWidth;

	[Attribute(defvalue: "30", uiwidget: UIWidgets.Slider, desc: "Length of the fan at the lower end, 0 = none [m]", params: "0 150 5", category: "Bed")]
	protected float m_fFanLength;

	[Attribute(defvalue: "50", uiwidget: UIWidgets.Slider, desc: "Widest the fan gets at its end, if the ground is open enough [m]", params: "2 120 1", category: "Bed")]
	protected float m_fFanWidth;

	[Attribute("0", UIWidgets.ComboBox, "Colour of the stones", "", { ParamEnum("Grey", "0"), ParamEnum("Tan sandstone", "1"), ParamEnum("Red", "2") }, category: "Stones")]
	protected int m_iStoneColour;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of stones and boulders", params: "0 3 0.05", category: "Stones")]
	protected float m_fStoneAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Size of stones and boulders", params: "0.3 3 0.05", category: "Stones")]
	protected float m_fStoneSize;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of dry branches caught at boulders", params: "0 3 0.05", category: "Plants")]
	protected float m_fDriftwoodAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of scrub along the edges", params: "0 3 0.05", category: "Plants")]
	protected float m_fScrubAmount;

	[Attribute(defvalue: "120", uiwidget: UIWidgets.SpinBox, desc: "Most stones per 100 m of wash", params: "0 1000 5", category: "Limits")]
	protected int m_iMaxStones;

	[Attribute(defvalue: "45", uiwidget: UIWidgets.SpinBox, desc: "Most plants per 100 m of wash", params: "0 500 5", category: "Limits")]
	protected int m_iMaxPlants;

#ifdef WORKBENCH

	protected static const float STEP = 3;					//!< [m] distance of the cross-sections
	protected static const float PROBE = 0.5;				//!< [m] steps across the wash
	protected static const float STRAIGHTNESS = 0.004;		//!< pull towards the line: lower ground further away has to be worth it
	protected static const int CHANNELS = 3;
	protected static const float CHANNEL_WANDER = 22;		//!< [m] length of the channels' curves
	protected static const float STREAK = 9;				//!< [m] length of stony and bare stretches

	protected static const ref array<string> COBBLES_GREY = {
		"{482C9CBC43435CC5}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_A_SandstoneGrey.et",
		"{88DAF4016B4013EF}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_B_SandstoneGrey.et",
		"{519088F590FBBD11}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_C_SandstoneGrey.et",
		"{DBF4A8B2B0C4312D}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_D_SandstoneGrey.et",
		"{A7ABE1C29E1A8EF4}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab_SandstoneGrey.et",
		"{74E69A5D0DD27A65}Prefabs/Rocks/Debris/Rock_Debris_DesertStone_SandstoneGrey.et",
		"{F3AED0B6C7AC1491}Prefabs/Rocks/Debris/Rock_Debris_WeatheredSandstoneBoulder_SandstoneGrey.et",
		"{8F2C6EC8CC4169A3}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk_SandstoneGrey.et"
	};

	protected static const ref array<string> BOULDERS_GREY = {
		"{6D8C0F3D5617945B}Prefabs/Rocks/Debris/Rock_DesertChunk_01_SandstoneGrey.et",
		"{2E65E92CD02DB8C8}Prefabs/Rocks/Debris/Rock_DesertChunk_02_SandstoneGrey.et",
		"{108B03AEE16AC5E9}Prefabs/Rocks/Debris/Rock_DesertChunk_03_SandstoneGrey.et",
		"{7F2FA2A62246B76D}Prefabs/Rocks/Debris/Rock_DesertChunk_04_SandstoneGrey.et",
		"{885AD3C0666808BC}Prefabs/Rocks/Debris/Rock_DesertChunk_05_SandstoneGrey.et",
		"{B35D01FE08861352}Prefabs/Rocks/Debris/Rock_DesertChunk_06_SandstoneGrey.et"
	};

	protected static const ref array<string> COBBLES_TAN = {
		"{40EC15DE74D94C83}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_A_Sandstone.et",
		"{686E953BE39A0E1F}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_B_Sandstone.et",
		"{569EA28C391DE541}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_C_Sandstone.et",
		"{6D4D60F813A46D4B}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_D_Sandstone.et",
		"{E4E09FF6D45D0C28}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab_Sandstone.et",
		"{EB8ACED1DDA088C9}Prefabs/Rocks/Debris/Rock_Debris_DesertStone_Sandstone.et",
		"{81BE8E6446F2B80E}Prefabs/Rocks/Debris/Rock_Debris_WeatheredSandstoneBoulder_Sandstone.et",
		"{F37C32578236F7E4}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk_Sandstone.et"
	};

	protected static const ref array<string> BOULDERS_TAN = {
		"{6A7370812B4DBEBD}Prefabs/Rocks/Debris/Rock_DesertChunk_01_Sandstone.et",
		"{CB246A9704477844}Prefabs/Rocks/Debris/Rock_DesertChunk_02_Sandstone.et",
		"{F9518D56B9E4D610}Prefabs/Rocks/Debris/Rock_DesertChunk_03_Sandstone.et",
		"{938F69807371C51A}Prefabs/Rocks/Debris/Rock_DesertChunk_04_Sandstone.et",
		"{B2522B6495738CFC}Prefabs/Rocks/Debris/Rock_DesertChunk_05_Sandstone.et",
		"{809AAD7AB9C2AD54}Prefabs/Rocks/Debris/Rock_DesertChunk_06_Sandstone.et"
	};

	protected static const ref array<string> COBBLES_RED = {
		"{E6B7EEECD459BBDC}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_A.et",
		"{4BD68074E684FEAE}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_B.et",
		"{EB70C255F8826F8F}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_C.et",
		"{EB2E83C5D658D88B}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_D.et",
		"{D88B38AF813B43F1}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab.et",
		"{A1C55F4DB20814DB}Prefabs/Rocks/Debris/Rock_Debris_DesertStone.et",
		"{87E3BEC2248B876F}Prefabs/Rocks/Debris/Rock_Debris_WeatheredSandstoneBoulder.et",
		"{EFC6D0CAE170D68F}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk.et"
	};

	protected static const ref array<string> BOULDERS_RED = {
		"{6662CE243F4B87FF}Prefabs/Rocks/Debris/Rock_DesertChunk_01.et",
		"{9AA43EB5B73DB299}Prefabs/Rocks/Debris/Rock_DesertChunk_02.et",
		"{B988FC66E3D349A8}Prefabs/Rocks/Debris/Rock_DesertChunk_03.et",
		"{79EE6E944859F1DD}Prefabs/Rocks/Debris/Rock_DesertChunk_04.et",
		"{7AE72AEBE3BAB14E}Prefabs/Rocks/Debris/Rock_DesertChunk_05.et",
		"{F1378C4C1EACA58E}Prefabs/Rocks/Debris/Rock_DesertChunk_06.et"
	};

	protected static const ref array<string> BRANCHES = {
		"{3D7FB651C9C11CCA}Prefabs/Vegetation/Plant/c_branches_debris_sparse_01.et",
		"{316C84B0306B198C}Prefabs/Vegetation/Plant/c_branches_debris_large_01.et"
	};

	// one species per colony; the same plants as in the scrub generator
	protected static const ref array<string> SCRUB = {
		"{E320908AB48A556F}Prefabs/Vegetation/Scrub/GZ_Scrub_Wormwood_01.et",
		"{8525F20E52D86818}Prefabs/Vegetation/Scrub/GZ_Scrub_Cushion_dry_01.et",
		"{D85893881E9B09D1}Prefabs/Vegetation/Scrub/GZ_Scrub_Saltbush_01.et",
		"{0E2849622335250D}Prefabs/Vegetation/Scrub/GZ_Scrub_Thistle_dry_01.et",
		"{3146C9F63A4FB19A}Prefabs/Vegetation/Bush/Calamagrostis_epigejos/B_Calamagrostis_epigejos_1_aut.et"
	};

	protected ref array<ref GZ_WashStation> m_aStations;

	//------------------------------------------------------------------------------------------------
	protected override string Label()
	{
		return "GZ dry wash";
	}

	//------------------------------------------------------------------------------------------------
	//! Follows the lowest ground beside the line and measures the floor every STEP metres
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

		float length;
		for (int l = 1; l < path.Count(); l++)
		{
			length += vector.DistanceXZ(path[l - 1], path[l]);
		}

		if (length < 5 * STEP)
		{
			PrintFormat("%1: the line is too short, it needs at least %2 m", Label(), 5 * STEP, level: LogLevel.WARNING);
			return false;
		}

		BaseWorld world = api.GetWorld();
		vector first = path[0];
		vector last = path[path.Count() - 1];
		bool reversed = world.GetSurfaceY(first[0], first[2]) < world.GetSurfaceY(last[0], last[2]);

		array<vector> centres = {};
		int count = Math.Floor(length / STEP) + 1;
		for (int i = 0; i < count; i++)
		{
			float at = i * STEP;
			if (reversed)
				at = length - i * STEP;

			centres.Insert(PlaceOnPath(path, at));
		}

		FollowFloor(world, centres);
		FollowFloor(world, centres);
		centres = SmoothPlaces(centres, 2);
		array<float> right = {};
		array<float> left = {};
		foreach (int c, vector centre : centres)
		{
			GZ_WashStation station = new GZ_WashStation();
			station.m_fAlong = c * STEP;
			station.m_vFlow = Direction(centres, c, 1);
			station.m_vRight = Vector(station.m_vFlow[2], 0, -station.m_vFlow[0]);
			centre[1] = world.GetSurfaceY(centre[0], centre[2]);
			station.m_vCentre = centre;

			vector before = Direction(centres, Math.Max(c - 3, 0), 1);
			vector after = Direction(centres, Math.Min(c + 3, count - 1), 1);
			float sine = Math.Clamp(before[2] * after[0] - before[0] * after[2], -1, 1);
			station.m_fBend = Math.Asin(sine) * Math.RAD2DEG * 10 / (6 * STEP);
			m_aStations.Insert(station);

			float widest = m_fMaxWidth;
			float fan = FanShare(station.m_fAlong, (count - 1) * STEP);
			if (fan > 0)
				widest = Math.Lerp(m_fMaxWidth, Math.Max(m_fMaxWidth, m_fFanWidth), fan);

			float level = centre[1];
			for (int s = -8; s <= 8; s++)
			{
				vector near = centre + station.m_vRight * (s * PROBE);
				level = Math.Min(level, world.GetSurfaceY(near[0], near[2]));
			}

			level += m_fFloodHeight;
			right.Insert(FloorWidth(world, station, 1, level, 0.5 * widest));
			left.Insert(FloorWidth(world, station, -1, level, 0.5 * widest));
		}

		right = SmoothValues(right, 2);
		left = SmoothValues(left, 2);
		foreach (int w, GZ_WashStation measured : m_aStations)
		{
			measured.m_fRight = right[w];
			measured.m_fLeft = left[w];
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected vector PlaceOnPath(notnull array<vector> path, float at)
	{
		float along;
		for (int i = 1, count = path.Count(); i < count; i++)
		{
			float length = vector.DistanceXZ(path[i - 1], path[i]);
			if (length > 0.001 && along + length >= at)
				return path[i - 1] + (path[i] - path[i - 1]) * Math.Clamp((at - along) / length, 0, 1);

			along += length;
		}

		return path[path.Count() - 1];
	}

	//------------------------------------------------------------------------------------------------
	//! Flat direction from the places before to the places after
	protected vector Direction(notnull array<vector> places, int index, int reach)
	{
		vector direction = places[Math.Min(index + reach, places.Count() - 1)] - places[Math.Max(index - reach, 0)];
		direction[1] = 0;
		float length = direction.Length();
		if (length < 0.001)
			return vector.Forward;

		return direction * (1 / length);
	}

	//------------------------------------------------------------------------------------------------
	//! Moves the places sideways to the lowest ground, neighbours together so the course stays calm
	protected void FollowFloor(BaseWorld world, notnull array<vector> centres)
	{
		array<float> offsets = {};
		array<vector> sides = {};
		int reach = Math.Floor(m_fSearchDistance / PROBE);
		foreach (int i, vector centre : centres)
		{
			vector flow = Direction(centres, i, 1);
			vector side = Vector(flow[2], 0, -flow[0]);
			float best = 1000000;
			float bestAside = 0;
			for (int s = -reach; s <= reach; s++)
			{
				float aside = s * PROBE;
				vector place = centre + side * aside;
				float height = world.GetSurfaceY(place[0], place[2]) + STRAIGHTNESS * aside * aside;
				if (height < best)
				{
					best = height;
					bestAside = aside;
				}
			}

			offsets.Insert(bestAside);
			sides.Insert(side);
		}

		offsets = SmoothValues(offsets, 3);
		for (int c = 0; c < centres.Count(); c++)
		{
			centres[c] = centres[c] + sides[c] * offsets[c];
		}
	}

	//------------------------------------------------------------------------------------------------
	protected array<float> SmoothValues(notnull array<float> values, int reach)
	{
		array<float> result = {};
		int last = values.Count() - 1;
		for (int i = 0; i <= last; i++)
		{
			float sum = 0;
			int from = Math.Max(i - reach, 0);
			int to = Math.Min(i + reach, last);
			for (int j = from; j <= to; j++)
			{
				sum += values[j];
			}

			result.Insert(sum / (to - from + 1));
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! The ends stay where they are
	protected array<vector> SmoothPlaces(notnull array<vector> places, int reach)
	{
		array<vector> result = {};
		int last = places.Count() - 1;
		for (int i = 0; i <= last; i++)
		{
			int own = Math.Min(reach, Math.Min(i, last - i));
			vector sum = vector.Zero;
			for (int j = i - own; j <= i + own; j++)
			{
				sum = sum + places[j];
			}

			result.Insert(sum * (1.0 / (2 * own + 1)));
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! 0 above the fan, 1 at its lower end
	protected float FanShare(float along, float length)
	{
		if (m_fFanLength <= 0)
			return 0;

		return Math.Clamp((along - length + m_fFanLength) / m_fFanLength, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	protected float FloorWidth(BaseWorld world, notnull GZ_WashStation station, int side, float level, float widest)
	{
		float width = 0;
		while (width + PROBE <= widest)
		{
			vector place = station.m_vCentre + station.m_vRight * (side * (width + PROBE));
			if (world.GetSurfaceY(place[0], place[2]) > level)
				break;

			width += PROBE;
		}

		return width;
	}

	//------------------------------------------------------------------------------------------------
	//! Narrow beds have one channel, wider ones two or three
	protected bool HasChannel(notnull GZ_WashStation station, int channel)
	{
		float width = station.m_fLeft + station.m_fRight;
		if (width < 7)
			return channel == 1;

		if (width < 15)
			return channel != 1;

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! \return metres to the right of the centre
	protected float ChannelAside(notnull GZ_WashStation station, int channel)
	{
		// the water presses to the outside of bends
		float place = (channel - 1) * 0.6 + 0.9 * (Colony(station.m_fAlong, 0, 10 + channel, CHANNEL_WANDER) - 0.5) - 0.3 * Math.Clamp(station.m_fBend / 12, -1, 1);
		place = Math.Clamp(place, -0.9, 0.9);
		if (place > 0)
			return place * station.m_fRight;

		return place * station.m_fLeft;
	}

	//------------------------------------------------------------------------------------------------
	protected bool InChannel(notnull GZ_WashStation station, float aside)
	{
		float half = 0.4 + 0.035 * (station.m_fLeft + station.m_fRight);
		for (int i = 0; i < CHANNELS; i++)
		{
			if (HasChannel(station, i) && Math.AbsFloat(aside - ChannelAside(station, i)) < half)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected override void DrawPreview()
	{
		int edge = ARGB(255, 255, 130, 20);
		int fan = ARGB(255, 255, 220, 0);
		int channel = ARGB(255, 0, 230, 255);
		float length = m_aStations[m_aStations.Count() - 1].m_fAlong;
		for (int i = 1, count = m_aStations.Count(); i < count; i++)
		{
			GZ_WashStation from = m_aStations[i - 1];
			GZ_WashStation to = m_aStations[i];
			int colour = edge;
			if (FanShare(to.m_fAlong, length) > 0)
				colour = fan;

			m_PreviewShapes.AddLine(OnGround(from, from.m_fRight), OnGround(to, to.m_fRight), colour);
			m_PreviewShapes.AddLine(OnGround(from, -from.m_fLeft), OnGround(to, -to.m_fLeft), colour);
			for (int c = 0; c < CHANNELS; c++)
			{
				if (HasChannel(from, c) && HasChannel(to, c))
					m_PreviewShapes.AddLine(OnGround(from, ChannelAside(from, c)), OnGround(to, ChannelAside(to, c)), channel);
			}

			if (i % 8 == 0)
				m_PreviewShapes.AddArrow(OnGround(to, 0), OnGround(to, 0) + to.m_vFlow * 4, 1, colour);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! World position a little above the ground, for the drawing
	protected vector OnGround(notnull GZ_WashStation station, float aside)
	{
		vector place = station.m_vCentre + station.m_vRight * aside;
		place[1] = GetWorld().GetSurfaceY(place[0], place[2]) + 0.25;
		return place;
	}

	//------------------------------------------------------------------------------------------------
	protected override void Report()
	{
		int count = m_aStations.Count();
		float narrowest = 1000000;
		float widest;
		float area;
		float climbs;
		float lowest = m_aStations[0].m_vCentre[1];
		vector climbsAt;
		foreach (GZ_WashStation station : m_aStations)
		{
			float width = station.m_fLeft + station.m_fRight;
			narrowest = Math.Min(narrowest, width);
			widest = Math.Max(widest, width);
			area += width * STEP;
			lowest = Math.Min(lowest, station.m_vCentre[1]);
			if (station.m_vCentre[1] - lowest > climbs)
			{
				climbs = station.m_vCentre[1] - lowest;
				climbsAt = station.m_vCentre;
			}
		}

		float length = m_aStations[count - 1].m_fAlong;
		float fall = m_aStations[0].m_vCentre[1] - m_aStations[count - 1].m_vCentre[1];
		PrintFormat("GZ dry wash: %1 m long, bed %2 to %3 m wide (%4 square metres), falls %5 m", length, narrowest, widest, area, fall, level: LogLevel.NORMAL);
		if (climbs > 0.6)
			PrintFormat("GZ dry wash: the ground climbs %1 m on the way down, most at %2: something blocks the wash there (a road?) or the line leaves the gully", climbs, climbsAt, level: LogLevel.WARNING);
	}

	//------------------------------------------------------------------------------------------------
	protected array<string> Cobbles()
	{
		if (m_iStoneColour == 1)
			return COBBLES_TAN;

		if (m_iStoneColour == 2)
			return COBBLES_RED;

		return COBBLES_GREY;
	}

	//------------------------------------------------------------------------------------------------
	protected array<string> Boulders()
	{
		if (m_iStoneColour == 1)
			return BOULDERS_TAN;

		if (m_iStoneColour == 2)
			return BOULDERS_RED;

		return BOULDERS_GREY;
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
		float length = m_aStations[m_aStations.Count() - 1].m_fAlong;
		m_iStonesAllowed = Math.Ceil(m_iMaxStones * length * 0.01);
		m_iPlantsAllowed = Math.Ceil(m_iMaxPlants * length * 0.01);

		vector from = m_aStations[0].m_vCentre;
		vector to = from;
		array<int> order = {};
		foreach (int i, GZ_WashStation corner : m_aStations)
		{
			order.Insert(i);
			for (int axis = 0; axis < 3; axis++)
			{
				from[axis] = Math.Min(from[axis], corner.m_vCentre[axis]);
				to[axis] = Math.Max(to[axis], corner.m_vCentre[axis]);
			}
		}

		// in a random order, so a limit thins out the whole wash and does not leave its end bare
		for (int j = order.Count() - 1; j > 0; j--)
		{
			int other = random.RandInt(0, j + 1);
			int keep = order[j];
			order[j] = order[other];
			order[other] = keep;
		}

		api.BeginEditSequence(source);
		DeleteAllChildren();
		SetupObstacles(from, to, true);
		foreach (int index : order)
		{
			GZ_WashStation station = m_aStations[index];
			if (station.m_fLeft + station.m_fRight < 1)
				continue;

			// the water drops the big stones first
			float coarse = m_fStoneSize * Math.Lerp(1.2, 0.7, station.m_fAlong / length) * Math.Lerp(1, 0.75, FanShare(station.m_fAlong, length));
			PlaceBedStones(api, source, random, station, coarse);
			PlaceBoulders(api, source, random, station, coarse);
			PlaceBankStones(api, source, random, station, coarse);
			PlaceScrub(api, source, random, station, 1, station.m_fRight);
			PlaceScrub(api, source, random, station, -1, station.m_fLeft);
		}

		api.EndEditSequence(source);
		m_Obstacles = null;
		PrintFormat("GZ dry wash: placed %1 stones and branches (limit %2), %3 plants (limit %4)", m_iStones, m_iStonesAllowed, m_iPlants, m_iPlantsAllowed, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected vector Beside(RandomGenerator random, notnull GZ_WashStation station, float aside)
	{
		return station.m_vCentre + station.m_vRight * aside + station.m_vFlow * (random.RandFloatXY(-0.5, 0.5) * STEP);
	}

	//------------------------------------------------------------------------------------------------
	//! Roads, tracks, powerlines, rivers and objects stay clear
	protected bool Blocked(vector position)
	{
		position[1] = GetWorld().GetSurfaceY(position[0], position[2]) + 0.6;
		return m_Obstacles.HasObstacle(position);
	}

	//------------------------------------------------------------------------------------------------
	//! Loose stones on the bars between the channels, in stony streaks with bare gravel between
	protected void PlaceBedStones(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_WashStation station, float coarse)
	{
		int count = Chance(random, 0.09 * (station.m_fLeft + station.m_fRight) * STEP * m_fStoneAmount);
		for (int i = 0; i < count; i++)
		{
			float aside = random.RandFloatXY(-station.m_fLeft, station.m_fRight);
			int row = Math.Floor(aside / 3);
			if (InChannel(station, aside) || Colony(station.m_fAlong, row, 20, STREAK) < 0.5)
				continue;

			vector position = Beside(random, station, aside);
			if (Blocked(position))
				continue;

			float dice = random.RandFloat01();
			SpawnStone(api, source, random, Pick(random, Cobbles()), position, coarse * Math.Lerp(0.12, 0.5, dice * dice), random.RandFloatXY(0.2, 0.45));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A boulder that split the flood: smaller stones settled in its shelter downstream, branches caught on its front
	protected void PlaceBoulders(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_WashStation station, float coarse)
	{
		if (random.RandFloat01() >= 0.2 * m_fStoneAmount)
			return;

		float aside = random.RandFloatXY(-0.85 * station.m_fLeft, 0.85 * station.m_fRight);
		vector position = Beside(random, station, aside);
		if (InChannel(station, aside) || Blocked(position))
			return;

		float dice = random.RandFloat01();
		float size = coarse * Math.Lerp(0.6, 1.7, dice * dice);
		if (!SpawnStone(api, source, random, Pick(random, Boulders()), position, size, random.RandFloatXY(0.25, 0.4)))
			return;

		int count = random.RandInt(2, 6);
		for (int i = 0; i < count; i++)
		{
			float behind = size * random.RandFloatXY(0.5, 1) + 1.6 * random.RandFloat01();
			vector place = position + station.m_vFlow * behind + station.m_vRight * (random.RandFloatXY(-0.6, 0.6) * size);
			SpawnStone(api, source, random, Pick(random, Cobbles()), place, coarse * random.RandFloatXY(0.14, 0.38), random.RandFloatXY(0.2, 0.45));
		}

		if (random.RandFloat01() >= 0.35 * m_fDriftwoodAmount || m_iStones >= m_iStonesAllowed)
			return;

		vector caught = position - station.m_vFlow * (0.55 * size) + station.m_vRight * (random.RandFloatXY(-0.2, 0.2) * size);
		caught[1] = api.GetWorld().GetSurfaceY(caught[0], caught[2]);
		if (Spawn(api, source, Pick(random, BRANCHES), caught, station.m_vFlow.ToYaw() + 90 + random.RandFloatXY(-25, 25), random.RandFloatXY(0.6, 1)))
			m_iStones++;
	}

	//------------------------------------------------------------------------------------------------
	//! Bigger stones at the foot of the outer bank, where the flood cuts into it
	protected void PlaceBankStones(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_WashStation station, float coarse)
	{
		float bend = Math.AbsFloat(station.m_fBend);
		if (bend < 4)
			return;

		float edge = station.m_fRight;
		int side = 1;
		if (station.m_fBend > 0)
		{
			side = -1;
			edge = station.m_fLeft;
		}

		int count = Chance(random, Math.Min(bend / 8, 1.5) * m_fStoneAmount);
		for (int i = 0; i < count; i++)
		{
			vector position = Beside(random, station, side * (edge - random.RandFloatXY(-0.3, 0.9)));
			if (!Blocked(position))
				SpawnStone(api, source, random, Pick(random, Cobbles()), position, coarse * random.RandFloatXY(0.3, 0.85), random.RandFloatXY(0.25, 0.45));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceScrub(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_WashStation station, int side, float edge)
	{
		int species = Math.Floor(Hash(Math.Floor(station.m_fAlong / COLONY_SIZE), 90 + side) * SCRUB.Count());
		species = Math.ClampInt(species, 0, SCRUB.Count() - 1);

		// a single plant on a bar now and then
		if (random.RandFloat01() < 0.05 * m_fScrubAmount)
		{
			float inside = side * random.RandFloat01() * edge;
			if (!InChannel(station, inside))
				PlacePlant(api, source, random, station, species, inside, 0.7);
		}

		if (Colony(station.m_fAlong, side, 30) < 0.5)
			return;

		int count = Chance(random, 1.6 * m_fScrubAmount);
		for (int i = 0; i < count; i++)
		{
			PlacePlant(api, source, random, station, species, side * (edge + random.RandFloatXY(-1, 3)), 1);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void PlacePlant(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_WashStation station, int species, float aside, float size)
	{
		vector position = Beside(random, station, aside);
		if (m_iPlants >= m_iPlantsAllowed || Blocked(position))
			return;

		BaseWorld world = api.GetWorld();
		position[1] = world.GetSurfaceY(position[0], position[2]);
		float slopeX = world.GetSurfaceY(position[0] + 0.5, position[2]) - world.GetSurfaceY(position[0] - 0.5, position[2]);
		float slopeZ = world.GetSurfaceY(position[0], position[2] + 0.5) - world.GetSurfaceY(position[0], position[2] - 0.5);
		if (slopeX * slopeX + slopeZ * slopeZ > 0.6)
			return; // steeper than about 38 degrees

		if (Spawn(api, source, SCRUB[species], position, random.RandFloatXY(0, 360), size * random.RandFloatXY(0.5, 0.9)))
			m_iPlants++;
	}

#endif // WORKBENCH
}
