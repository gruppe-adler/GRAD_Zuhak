//! Kinds of river reach (the values of GZ_RiverReachPointData.m_iReach)
class GZ_RiverReachKind
{
	static const int AUTO = 0;
	static const int POOL = 1;
	static const int RIFFLE = 2;
	static const int RAPID = 3;

	static string Name(int kind)
	{
		array<string> names = {"auto", "pool", "riffle", "rapid"};
		if (kind < 0 || kind >= names.Count())
			return "?";

		return names[kind];
	}
}

//! Per-point setting for the river reach generator: add it under a point's Data. It counts from this point to the next one
class GZ_RiverReachPointData : ShapePointDataScriptBase
{
	[Attribute("0", UIWidgets.ComboBox, "The kind of river from this point to the next one", "", { ParamEnum("Auto (by slope and bends)", "0"), ParamEnum("Pool: calm, deep", "1"), ParamEnum("Riffle: shallow, cobbles", "2"), ParamEnum("Rapid: steep, boulders", "3") })]
	int m_iReach;
}

[EntityEditorProps(category: "GameScripted/Generators", description: "River reach generator: splits a stretch of an existing river into pools, riffles and rapids and dresses each its own way", dynamicBox: true, visible: false)]
class GZ_RiverReachGeneratorEntityClass : SCR_LineGeneratorBaseEntityClass
{
}

//! One cross-section of the river
class GZ_RiverStation
{
	vector m_vCentre;		// middle of the visible water, at the water surface (world)
	vector m_vFlow;			// flat direction the water moves in
	vector m_vRight;		// flat, to the right looking downstream
	float m_fAlong;			// metres downstream from the start of the stretch
	float m_fHalfWidth;		// half of the visible water
	float m_fDepth;			// deepest place
	float m_fSlope;			// fall per metre, smoothed
	float m_fBend;			// degrees per 10 m, positive turns right
	int m_iKind;
	bool m_bRiffleHead;		// first station of a riffle or rapid
	float m_fBarRight;		// width of flat, low ground beside the water, 0 = no gravel bar
	float m_fBarLeft;
}

//! Place this entity as a child of its own spline or polyline, drawn roughly along a stretch of a river that already exists.
//! It finds that river, follows its water from the point nearest to the line's start to the one nearest to its end, and
//! changes neither the river nor the ground.
//! - rapids where the water falls steeply, broken by small pools; pools in bends; riffles and pools in turns elsewhere,
//!   in uneven lengths (see Pool Spacing)
//! - stones, driftwood, willows, reeds, foam and sound by reach; plants in colonies with gaps, so the water stays visible
//! - gravel bars where the ground beside the water is already low and flat: inside of bends, and patches on straights
//! With Preview Only ticked it only draws the reaches: blue pool, cyan riffle, white rapid, yellow gravel bar.
class GZ_RiverReachGeneratorEntity : SCR_LineGeneratorBaseEntity
{
	[Attribute(defvalue: "1", desc: "Only draw the reaches, place nothing and delete nothing", category: "River")]
	protected bool m_bPreviewOnly;

	[Attribute(defvalue: "0", desc: "Tick to run again (the box clears itself)", category: "River")]
	protected bool m_bRegenerate; //!< used as a button, never saved to the layer

	[Attribute(defvalue: "30", uiwidget: UIWidgets.Slider, desc: "The river has to be this close to both ends of the line [m]", params: "2 100 1", category: "River")]
	protected float m_fSearchDistance;

	[Attribute(defvalue: "1.5", uiwidget: UIWidgets.Slider, desc: "Water falling more than this is a rapid [percent]", params: "0.3 10 0.1", category: "Reaches")]
	protected float m_fRapidSlope;

	[Attribute(defvalue: "0.3", uiwidget: UIWidgets.Slider, desc: "Water falling less than this is mostly pool, more is mostly riffle [percent]", params: "0 3 0.05", category: "Reaches")]
	protected float m_fRiffleSlope;

	[Attribute(defvalue: "6", uiwidget: UIWidgets.Slider, desc: "Length of one pool and riffle together, in water widths. Gravel rivers: about 5 to 7", params: "2 15 0.5", category: "Reaches")]
	protected float m_fPoolSpacing;

	[Attribute(defvalue: "12", uiwidget: UIWidgets.Slider, desc: "Bends sharper than this become pools [deg per 10 m]", params: "3 60 1", category: "Reaches")]
	protected float m_fPoolBend;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of stones in the water and on gravel bars", params: "0 3 0.05", category: "Amounts")]
	protected float m_fStoneAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of willow bushes and trees", params: "0 3 0.05", category: "Amounts")]
	protected float m_fWillowAmount;

	[Attribute(defvalue: "0.4", uiwidget: UIWidgets.Slider, desc: "Amount of reeds, only at pools", params: "0 3 0.05", category: "Amounts")]
	protected float m_fReedAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of driftwood on gravel bars", params: "0 3 0.05", category: "Amounts")]
	protected float m_fDriftwoodAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of foam and splash effects", params: "0 3 0.05", category: "Amounts")]
	protected float m_fEffectAmount;

	[Attribute(defvalue: "1", desc: "One waterfall sound in the middle of every rapid of 12 m or more", category: "Amounts")]
	protected bool m_bRapidSound;

	[Attribute(defvalue: "150", uiwidget: UIWidgets.SpinBox, desc: "Most stones per 100 m of river", params: "0 1000 5", category: "Limits")]
	protected int m_iMaxStones;

	[Attribute(defvalue: "45", uiwidget: UIWidgets.SpinBox, desc: "Most plants per 100 m of river", params: "0 500 5", category: "Limits")]
	protected int m_iMaxPlants;

	[Attribute(defvalue: "8", uiwidget: UIWidgets.SpinBox, desc: "Most effects per 100 m of river", params: "0 60 1", category: "Limits")]
	protected int m_iMaxEffects;

#ifdef WORKBENCH

	protected static const float STEP = 2;					//!< [m] distance of the cross-sections
	protected static const float PROBE = 0.25;				//!< [m] steps across the river
	protected static const float SLOPE_REACH = 14;			//!< [m] slope is averaged this far up and down
	protected static const float BEND_REACH = 8;			//!< [m] same for the bends
	protected static const float MIN_REACH = 4;			//!< [m] shorter reaches join their neighbour
	protected static const float RAPID_SPACING = 4;			//!< length of one rapid with the small pool below it, in water widths
	protected static const float RAPID_SHARE = 0.75;		//!< share of the rapid in that
	protected static const float BAR_HEIGHT = 0.5;			//!< [m] ground up to this much above the water can be a gravel bar
	protected static const float BAR_MIN = 1.5;			//!< [m] narrowest bar
	protected static const float BAR_MAX = 8;				//!< [m] widest bar
	protected static const float BAR_PATCHES = 0.68;		//!< higher = fewer bars on straights
	protected static const float COLONY_SIZE = 14;			//!< [m] length of willow colonies and gaps along the bank
	protected static const float DEFAULT_OFFSET_UP = 0.139;	//!< [m] water above the river's line in the game's river prefab

	protected static const string SOUND = "{F70A3289977E44EA}Prefabs/Sounds/Sources/SoundSource_WaterFall_Medium.et";
	protected static const string FX_GENTLE = "{6A4B3789F1C2B831}Prefabs/Particles/Water/GZ_Rapids_Gentle.et";
	protected static const string FX_ROUGH = "{6A4B0A4A7EF8957C}Prefabs/Particles/Water/GZ_Rapids_Rough.et";
	protected static const string FX_ROCK = "{6A4BEDE6350806A7}Prefabs/Particles/Water/GZ_Rapids_Rock.et";
	protected static const string FX_RIFFLE = "{6A4B81C2E9063002}Prefabs/Particles/Water/GZ_RiverRiffle_Wide_2K.et";

	protected static const ref array<string> COBBLES = {
		"{482C9CBC43435CC5}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_A_SandstoneGrey.et",
		"{88DAF4016B4013EF}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_B_SandstoneGrey.et",
		"{519088F590FBBD11}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_C_SandstoneGrey.et",
		"{DBF4A8B2B0C4312D}Prefabs/Rocks/Debris/Rock_Debris_DesertMonolith_D_SandstoneGrey.et",
		"{A7ABE1C29E1A8EF4}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab_SandstoneGrey.et",
		"{74E69A5D0DD27A65}Prefabs/Rocks/Debris/Rock_Debris_DesertStone_SandstoneGrey.et",
		"{F3AED0B6C7AC1491}Prefabs/Rocks/Debris/Rock_Debris_WeatheredSandstoneBoulder_SandstoneGrey.et",
		"{8F2C6EC8CC4169A3}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk_SandstoneGrey.et"
	};

	protected static const ref array<string> BOULDERS = {
		"{6B81A4C3E93F2316}Prefabs/Rocks/Granite/GZ_GraniteBeachStone_01.et",
		"{6B81A4C3E93F2317}Prefabs/Rocks/Granite/GZ_GraniteBeachStone_02.et",
		"{6B81A4C3E93F2318}Prefabs/Rocks/Granite/GZ_GraniteBeachStone_03.et"
	};

	protected static const ref array<string> WILLOW_BUSHES = {
		"{124518D13290A687}Prefabs/Vegetation/Bush/b_salix_cinerea_0.et",
		"{BA785041AC632123}Prefabs/Vegetation/Bush/b_salix_cinerea_1.et",
		"{23C0BE9D80929DBD}Prefabs/Vegetation/Bush/b_salix_cinerea_1w.et"
	};

	protected static const ref array<string> WILLOW_TREES = {
		"{6C788B70DF94793B}Prefabs/Vegetation/Tree/t_salix_fragilis/t_salix_fragilis_2s.et",
		"{1B72E3F82B36964B}Prefabs/Vegetation/Tree/t_salix_fragilis/t_salix_fragilis_3s.et"
	};

	protected static const ref array<string> REEDS = {
		"{077C695F02F4312C}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_phragmites_australis_1.et",
		"{516D7C7E2AB8D436}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_phragmites_australis_1b.et"
	};

	protected static const ref array<string> DRIFTWOOD = {
		"{EAC4A761421804BD}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_01.et",
		"{86909381FEDC8B93}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_02.et",
		"{630CDF78F2391CF8}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_03.et"
	};

	protected ref array<ref GZ_RiverStation> m_aStations;
	protected ref array<ShapeEntity> m_aNearShapes;
	protected ref SCR_DebugShapeManager m_PreviewShapes;
	protected ref map<string, vector> m_mBoundsMin;
	protected ref map<string, vector> m_mBoundsMax;
	protected ref SCR_ObstacleDetector m_Obstacles;
	protected int m_iStones;
	protected int m_iPlants;
	protected int m_iEffects;
	protected int m_iStonesAllowed;
	protected int m_iPlantsAllowed;
	protected int m_iEffectsAllowed;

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
			Run();
		else
			Print("GZ river reaches: put me inside a spline or polyline along the river first", LogLevel.WARNING);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void Run()
	{
		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring() || !api.AreGeneratorEventsEnabled() || !m_ParentShapeSource)
			return;

		m_PreviewShapes = new SCR_DebugShapeManager(); // the old drawing goes with the old manager
		if (!ReadRiver(api))
			return;

		Classify();
		FindBars(api.GetWorld());
		DrawPreview();
		Report();

		if (!m_bPreviewOnly && m_bEnableGeneration)
			Dress(api);
	}

	//------------------------------------------------------------------------------------------------
	//! Finds the river the line was drawn along and measures its water every STEP metres
	protected bool ReadRiver(WorldEditorAPI api)
	{
		m_aStations = {};
		ShapeEntity shape = ShapeEntity.Cast(api.SourceToEntity(m_ParentShapeSource));
		if (!shape)
			return false;

		array<vector> line = {};
		shape.GetPointsPositions(line);
		if (line.Count() < 2)
			return false;

		vector lineStart = shape.CoordToParent(line[0]);
		vector lineEnd = shape.CoordToParent(line[line.Count() - 1]);

		// the river closest to both ends. The rivers are read from their lines, the way the game's obstacle detector does
		float reach = m_fSearchDistance + 50;
		vector boxMin = Vector(Math.Min(lineStart[0], lineEnd[0]) - reach, Math.Min(lineStart[1], lineEnd[1]) - reach, Math.Min(lineStart[2], lineEnd[2]) - reach);
		vector boxMax = Vector(Math.Max(lineStart[0], lineEnd[0]) + reach, Math.Max(lineStart[1], lineEnd[1]) + reach, Math.Max(lineStart[2], lineEnd[2]) + reach);
		m_aNearShapes = {};
		api.GetWorld().QueryEntitiesByAABB(boxMin, boxMax, CollectShape);

		ShapeEntity foundShape;
		IEntitySource foundSource;
		array<vector> path = {};
		float best = 1000000;
		float bestStart;
		float bestEnd;
		float startAt;
		float endAt;
		int riverCount;
		foreach (ShapeEntity riverShape : m_aNearShapes)
		{
			IEntitySource riverSource = RiverOf(api.EntityToSource(riverShape));
			if (!riverSource)
				continue;

			array<vector> points = WorldCurve(riverShape);
			if (points.Count() < 2)
				continue;

			riverCount++;
			float distanceStart;
			float distanceEnd;
			float alongStart = Nearest(points, lineStart, distanceStart);
			float alongEnd = Nearest(points, lineEnd, distanceEnd);
			if (distanceStart + distanceEnd >= best)
				continue;

			best = distanceStart + distanceEnd;
			bestStart = distanceStart;
			bestEnd = distanceEnd;
			foundShape = riverShape;
			foundSource = riverSource;
			path = points;
			startAt = alongStart;
			endAt = alongEnd;
		}

		int shapeCount = m_aNearShapes.Count();
		m_aNearShapes = null;
		if (!foundShape)
		{
			PrintFormat("GZ river reaches: no river near the line (%1 lines looked at, from %2 to %3)", shapeCount, lineStart, lineEnd, level: LogLevel.WARNING);
			return false;
		}

		if (bestStart > m_fSearchDistance || bestEnd > m_fSearchDistance)
		{
			PrintFormat("GZ river reaches: the closest of %1 rivers is %2 m from the line's start and %3 m from its end, allowed are %4 m", riverCount, bestStart, bestEnd, m_fSearchDistance, level: LogLevel.WARNING);
			return false;
		}

		array<float> widths = ReadWidths(foundShape, api.EntityToSource(foundShape), foundSource, path);
		LogEngineRivers(api.GetWorld(), lineStart);

		if (startAt > endAt)
		{
			float swap = startAt;
			startAt = endAt;
			endAt = swap;
		}

		if (endAt - startAt < 3 * STEP)
		{
			Print("GZ river reaches: the stretch is too short", LogLevel.WARNING);
			return false;
		}

		// the points lie on the river's line, the water is drawn a little above it
		float offsetUp = DEFAULT_OFFSET_UP;
		bool reverseFlow;
		foundSource.Get("SplineOffsetUp", offsetUp);
		foundSource.Get("ReverseFlow", reverseFlow);

		// the water moves from the last point to the first, unless ReverseFlow is set
		BaseWorld world = api.GetWorld();
		int count = Math.Floor((endAt - startAt) / STEP) + 1;
		for (int i = 0; i < count; i++)
		{
			float at = startAt + i * STEP;
			if (!reverseFlow)
				at = endAt - i * STEP;

			vector position;
			vector direction;
			float width;
			SamplePath(path, widths, at, position, direction, width);
			if (!reverseFlow)
				direction = direction * -1;

			GZ_RiverStation station = new GZ_RiverStation();
			station.m_fAlong = i * STEP;
			station.m_vFlow = direction;
			station.m_vRight = Vector(direction[2], 0, -direction[0]);
			position[1] = position[1] + offsetUp;
			MeasureWater(world, station, position, width * 0.5);
			m_aStations.Insert(station);
		}

		Smooth();
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! World query callback
	protected bool CollectShape(IEntity entity)
	{
		ShapeEntity shape = ShapeEntity.Cast(entity);
		if (shape)
			m_aNearShapes.Insert(shape);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! \return the river that sits on this line, null if there is none
	protected IEntitySource RiverOf(IEntitySource shapeSource)
	{
		if (!shapeSource)
			return null;

		for (int i = 0, count = shapeSource.GetNumChildren(); i < count; i++)
		{
			IEntitySource child = shapeSource.GetChild(i);
			typename type = child.GetClassName().ToType();
			if (type && type.IsInherited(RiverEntity))
				return child;
		}

		return null;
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
	//! Full width of the river's strip at every point of the curve: its own width, or what its line's points set, in between evenly
	protected array<float> ReadWidths(notnull ShapeEntity shape, notnull IEntitySource shapeSource, notnull IEntitySource riverSource, notnull array<vector> path)
	{
		float ownWidth;
		riverSource.Get("Width", ownWidth);

		array<vector> anchors = {};
		shape.GetPointsPositions(anchors);
		BaseContainerList pointSources = shapeSource.GetObjectArray("Points");
		array<float> anchorAlong = {};
		array<float> anchorWidths = {};
		foreach (int i, vector anchor : anchors)
		{
			float width = ownWidth;
			BaseContainerList dataSources;
			if (pointSources && i < pointSources.Count())
				dataSources = pointSources.Get(i).GetObjectArray("Data");

			for (int d = 0; dataSources && d < dataSources.Count(); d++)
			{
				BaseContainer data = dataSources.Get(d);
				if (data.GetClassName() == "RiverPointData" && data.IsVariableSet("WidthOverride"))
					data.Get("FixedWidth", width);
			}

			float distance;
			anchorAlong.Insert(Nearest(path, shape.CoordToParent(anchor), distance));
			anchorWidths.Insert(width);
		}

		array<float> result = {};
		float along;
		int next;
		foreach (int p, vector point : path)
		{
			if (p > 0)
				along += vector.DistanceXZ(path[p - 1], point);

			while (next < anchorAlong.Count() - 1 && anchorAlong[next] < along)
			{
				next++;
			}

			float at = anchorWidths[next];
			if (next > 0 && anchorAlong[next] > anchorAlong[next - 1])
			{
				float share = Math.Clamp((along - anchorAlong[next - 1]) / (anchorAlong[next] - anchorAlong[next - 1]), 0, 1);
				at = Math.Lerp(anchorWidths[next - 1], anchorWidths[next], share);
			}

			result.Insert(at);
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! Tells what the engine's own list of rivers gives. The scrub generator relies on it, this generator does not
	protected void LogEngineRivers(BaseWorld world, vector position)
	{
		array<RiverEntity> rivers = {};
		RiverEntity.GetExistingInstances(rivers);
		int inWorld;
		int withParent;
		int withCurve;
		float closest = 1000000;
		foreach (RiverEntity river : rivers)
		{
			if (!river || river.GetWorld() != world)
				continue;

			inWorld++;
			if (river.GetParent())
				withParent++;

			array<vector> points = {};
			array<float> widths = {};
			if (!river.GetCentralPolyline(points, widths, 0.5) || points.Count() < 2)
				continue;

			withCurve++;
			float distance;
			Nearest(points, position, distance);
			closest = Math.Min(closest, distance);
		}

		PrintFormat("GZ river reaches: engine river list: %1 rivers, %2 in this world, %3 of them with a parent, %4 with a curve, closest %5 m", rivers.Count(), inWorld, withParent, withCurve, closest, level: LogLevel.NORMAL);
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
	protected void SamplePath(notnull array<vector> path, notnull array<float> widths, float at, out vector position, out vector direction, out float width)
	{
		float along;
		for (int i = 1, count = path.Count(); i < count; i++)
		{
			vector part = path[i] - path[i - 1];
			vector flat = part;
			flat[1] = 0;
			float length = flat.Length();
			if (length < 0.001)
				continue;

			position = path[i];
			direction = flat * (1 / length);
			width = widths[i];
			if (along + length >= at)
			{
				float share = Math.Clamp((at - along) / length, 0, 1);
				position = path[i - 1] + part * share;
				width = Math.Lerp(widths[i - 1], widths[i], share);
				return;
			}

			along += length;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The part of the river's strip that the ground does not cover, starting from its deepest place
	protected void MeasureWater(BaseWorld world, notnull GZ_RiverStation station, vector middle, float halfStrip)
	{
		int reach = Math.Floor(halfStrip / PROBE);
		float deepest = -1000000;
		int deepestAt;
		for (int i = -reach; i <= reach; i++)
		{
			float depth = DepthAt(world, middle, station.m_vRight, i * PROBE);
			if (depth > deepest)
			{
				deepest = depth;
				deepestAt = i;
			}
		}

		station.m_vCentre = middle;
		station.m_fDepth = Math.Max(deepest, 0);
		if (deepest <= 0)
			return; // dry: half width stays 0

		int right = deepestAt;
		while (right < reach && DepthAt(world, middle, station.m_vRight, (right + 1) * PROBE) > 0)
		{
			right++;
		}

		int left = deepestAt;
		while (left > -reach && DepthAt(world, middle, station.m_vRight, (left - 1) * PROBE) > 0)
		{
			left--;
		}

		station.m_fHalfWidth = 0.5 * (right - left + 1) * PROBE;
		station.m_vCentre = middle + station.m_vRight * (0.5 * (right + left) * PROBE);
	}

	//------------------------------------------------------------------------------------------------
	protected float DepthAt(BaseWorld world, vector middle, vector right, float aside)
	{
		vector position = middle + right * aside;
		return middle[1] - world.GetSurfaceY(position[0], position[2]);
	}

	//------------------------------------------------------------------------------------------------
	//! Slope and bend over a longer distance, so single points of the river's line do not count
	protected void Smooth()
	{
		int last = m_aStations.Count() - 1;
		int slopeReach = Math.Ceil(SLOPE_REACH / STEP);
		int bendReach = Math.Ceil(BEND_REACH / STEP);
		foreach (int i, GZ_RiverStation station : m_aStations)
		{
			GZ_RiverStation above = m_aStations[Math.ClampInt(i - slopeReach, 0, last)];
			GZ_RiverStation below = m_aStations[Math.ClampInt(i + slopeReach, 0, last)];
			float length = below.m_fAlong - above.m_fAlong;
			if (length > 0)
				station.m_fSlope = (above.m_vCentre[1] - below.m_vCentre[1]) / length;

			GZ_RiverStation before = m_aStations[Math.ClampInt(i - bendReach, 0, last)];
			GZ_RiverStation after = m_aStations[Math.ClampInt(i + bendReach, 0, last)];
			float bendLength = after.m_fAlong - before.m_fAlong;
			if (bendLength > 0)
			{
				float sine = Math.Clamp(vector.Dot(before.m_vRight, after.m_vFlow), -1, 1);
				station.m_fBend = Math.Asin(sine) * Math.RAD2DEG * 10 / bendLength;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Classify()
	{
		float widthSum;
		foreach (GZ_RiverStation measured : m_aStations)
		{
			widthSum += 2 * measured.m_fHalfWidth;
		}

		float meanWidth = widthSum / m_aStations.Count();
		float cycle = Math.Max(m_fPoolSpacing * meanWidth, 4 * MIN_REACH);
		float rapidCycle = Math.Max(RAPID_SPACING * meanWidth, 4 * MIN_REACH);
		array<vector> wantedPlaces = {};
		array<int> wantedKinds = {};
		WantedReaches(wantedPlaces, wantedKinds);

		// every pool and riffle gets its own length
		float cycleStart;
		float cycleStretch = Math.Lerp(0.6, 1.5, Hash(0, 50));
		int cycleNumber;
		foreach (GZ_RiverStation station : m_aStations)
		{
			float slope = station.m_fSlope * 100;
			float length = cycle * cycleStretch;
			if (slope >= m_fRapidSlope)
				length = rapidCycle * cycleStretch;

			if (station.m_fAlong - cycleStart >= length)
			{
				cycleStart = station.m_fAlong;
				cycleNumber++;
				cycleStretch = Math.Lerp(0.6, 1.5, Hash(cycleNumber, 50));
			}

			float phase = (station.m_fAlong - cycleStart) / length;
			float riffleShare = 0.35;
			if (slope >= m_fRiffleSlope)
				riffleShare = 0.6;

			riffleShare = riffleShare * Math.Lerp(0.7, 1.3, Hash(cycleNumber, 51));
			if (slope >= m_fRapidSlope && phase < RAPID_SHARE)
				station.m_iKind = GZ_RiverReachKind.RAPID;
			else if (slope >= m_fRapidSlope)
				station.m_iKind = GZ_RiverReachKind.POOL;
			else if (Math.AbsFloat(station.m_fBend) >= m_fPoolBend)
				station.m_iKind = GZ_RiverReachKind.POOL;
			else if (phase < riffleShare)
				station.m_iKind = GZ_RiverReachKind.RIFFLE;
			else
				station.m_iKind = GZ_RiverReachKind.POOL;
		}

		JoinShortReaches();

		// what the points of the line ask for wins, so it comes after the joining
		foreach (GZ_RiverStation asked : m_aStations)
		{
			int kind = WantedAt(asked.m_vCentre, wantedPlaces, wantedKinds);
			if (kind != GZ_RiverReachKind.AUTO)
				asked.m_iKind = kind;
		}

		int previous = GZ_RiverReachKind.POOL;
		foreach (GZ_RiverStation marked : m_aStations)
		{
			marked.m_bRiffleHead = marked.m_iKind != previous && marked.m_iKind != GZ_RiverReachKind.POOL;
			previous = marked.m_iKind;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The line's points in world space and the reach each asks for
	protected void WantedReaches(notnull array<vector> places, notnull array<int> kinds)
	{
		array<vector> anchors = GetWorldAnchorPoints(m_ParentShapeSource);
		if (!anchors)
			return;

		map<int, ref ShapePointDataScriptBase> data = GetFirstPointDataMap(GZ_RiverReachPointData);
		foreach (int i, vector anchor : anchors)
		{
			int kind = GZ_RiverReachKind.AUTO;
			ShapePointDataScriptBase entry;
			if (data && data.Find(i, entry))
			{
				GZ_RiverReachPointData wanted = GZ_RiverReachPointData.Cast(entry);
				if (wanted)
					kind = wanted.m_iReach;
			}

			places.Insert(anchor);
			kinds.Insert(kind);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \return the kind asked for on the part of the drawn line closest to the position
	protected int WantedAt(vector position, notnull array<vector> places, notnull array<int> kinds)
	{
		int result = GZ_RiverReachKind.AUTO;
		float closest = 1000000;
		vector flat = Vector(position[0], 0, position[2]);
		for (int i = 1, count = places.Count(); i < count; i++)
		{
			vector from = Vector(places[i - 1][0], 0, places[i - 1][2]);
			vector to = Vector(places[i][0], 0, places[i][2]);
			float distance = Math3D.PointLineSegmentDistance(flat, from, to);
			if (distance < closest)
			{
				closest = distance;
				result = kinds[i - 1];
			}
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	protected void JoinShortReaches()
	{
		int start = 0;
		int count = m_aStations.Count();
		for (int i = 1; i <= count; i++)
		{
			if (i < count && m_aStations[i].m_iKind == m_aStations[start].m_iKind)
				continue;

			if ((i - start) * STEP < MIN_REACH && start > 0)
			{
				for (int j = start; j < i; j++)
				{
					m_aStations[j].m_iKind = m_aStations[start - 1].m_iKind;
				}
			}

			start = i;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Low, flat ground beside the water. In a clear bend the inside carries the bar, straights have single patches
	protected void FindBars(BaseWorld world)
	{
		foreach (GZ_RiverStation station : m_aStations)
		{
			if (station.m_fHalfWidth <= 0)
				continue;

			if (station.m_fBend >= 4 || (station.m_fBend > -4 && Colony(station.m_fAlong, 1, 3) > BAR_PATCHES))
				station.m_fBarRight = BarWidth(world, station, 1);

			if (station.m_fBend <= -4 || (station.m_fBend < 4 && Colony(station.m_fAlong, -1, 3) > BAR_PATCHES))
				station.m_fBarLeft = BarWidth(world, station, -1);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected float BarWidth(BaseWorld world, notnull GZ_RiverStation station, int side)
	{
		float width;
		while (width < BAR_MAX)
		{
			float aside = side * (station.m_fHalfWidth + width + PROBE);
			if (-DepthAt(world, station.m_vCentre, station.m_vRight, aside) > BAR_HEIGHT)
				break;

			width += PROBE;
		}

		if (width < BAR_MIN)
			return 0;

		return width;
	}

	//------------------------------------------------------------------------------------------------
	protected int KindColour(int kind)
	{
		if (kind == GZ_RiverReachKind.RAPID)
			return ARGB(255, 255, 255, 255);

		if (kind == GZ_RiverReachKind.RIFFLE)
			return ARGB(255, 0, 230, 255);

		return ARGB(255, 30, 80, 255);
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawPreview()
	{
		vector up = vector.Up * 0.15;
		for (int i = 1, count = m_aStations.Count(); i < count; i++)
		{
			GZ_RiverStation from = m_aStations[i - 1];
			GZ_RiverStation to = m_aStations[i];
			int colour = KindColour(to.m_iKind);
			m_PreviewShapes.AddLine(from.m_vCentre + from.m_vRight * from.m_fHalfWidth + up, to.m_vCentre + to.m_vRight * to.m_fHalfWidth + up, colour);
			m_PreviewShapes.AddLine(from.m_vCentre - from.m_vRight * from.m_fHalfWidth + up, to.m_vCentre - to.m_vRight * to.m_fHalfWidth + up, colour);
			m_PreviewShapes.AddLine(to.m_vCentre - to.m_vRight * to.m_fHalfWidth + up, to.m_vCentre + to.m_vRight * to.m_fHalfWidth + up, colour);

			int barColour = ARGB(255, 255, 210, 0);
			if (to.m_fBarRight > 0)
				m_PreviewShapes.AddLine(to.m_vCentre + to.m_vRight * to.m_fHalfWidth + up, to.m_vCentre + to.m_vRight * (to.m_fHalfWidth + to.m_fBarRight) + up, barColour);

			if (to.m_fBarLeft > 0)
				m_PreviewShapes.AddLine(to.m_vCentre - to.m_vRight * to.m_fHalfWidth + up, to.m_vCentre - to.m_vRight * (to.m_fHalfWidth + to.m_fBarLeft) + up, barColour);

			if (i % 10 == 0)
				m_PreviewShapes.AddArrow(to.m_vCentre + up, to.m_vCentre + to.m_vFlow * 4 + up, 1, colour);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Report()
	{
		array<int> metres = {0, 0, 0, 0};
		float uphill;
		float highest = m_aStations[0].m_vCentre[1];
		float lowest = highest;
		float narrowest = 1000000;
		float widest;
		int dry;
		int bars;
		foreach (GZ_RiverStation station : m_aStations)
		{
			metres[station.m_iKind] = metres[station.m_iKind] + STEP;
			lowest = Math.Min(lowest, station.m_vCentre[1]);
			uphill = Math.Max(uphill, station.m_vCentre[1] - lowest);
			narrowest = Math.Min(narrowest, 2 * station.m_fHalfWidth);
			widest = Math.Max(widest, 2 * station.m_fHalfWidth);
			if (station.m_fHalfWidth <= 0)
				dry++;

			if (station.m_fBarLeft > 0 || station.m_fBarRight > 0)
				bars++;
		}

		PrintFormat("GZ river reaches: %1 m of river: pool %2 m, riffle %3 m, rapid %4 m, gravel bars along %5 m", m_aStations[m_aStations.Count() - 1].m_fAlong, metres[1], metres[2], metres[3], bars * STEP, level: LogLevel.NORMAL);
		PrintFormat("GZ river reaches: visible water %1 to %2 m wide, falls %3 m, ground covers it for %4 m", narrowest, widest, highest - lowest, dry * STEP, level: LogLevel.NORMAL);
		if (uphill > 0.05)
			PrintFormat("GZ river reaches: the water climbs up to %1 m on its way down, lower the river's points there", uphill, level: LogLevel.WARNING);
	}

	//------------------------------------------------------------------------------------------------
	protected void Dress(WorldEditorAPI api)
	{
		IEntitySource source = api.EntityToSource(this);
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed);

		m_mBoundsMin = new map<string, vector>();
		m_mBoundsMax = new map<string, vector>();
		m_iStones = 0;
		m_iPlants = 0;
		m_iEffects = 0;
		float hundreds = m_aStations[m_aStations.Count() - 1].m_fAlong * 0.01;
		m_iStonesAllowed = Math.Ceil(m_iMaxStones * hundreds);
		m_iPlantsAllowed = Math.Ceil(m_iMaxPlants * hundreds);
		m_iEffectsAllowed = Math.Ceil(m_iMaxEffects * hundreds);

		api.BeginEditSequence(source);
		DeleteAllChildren();
		SetupObstacles();

		// in a random order, so a limit thins out the whole stretch and does not leave its end bare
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
			GZ_RiverStation station = m_aStations[index];
			if (station.m_fHalfWidth <= 0)
				continue;

			PlaceEffects(api, source, random, station);
			PlaceStones(api, source, random, station);
			PlaceBar(api, source, random, station, 1, station.m_fBarRight);
			PlaceBar(api, source, random, station, -1, station.m_fBarLeft);
			PlacePlants(api, source, random, station, 1, station.m_fBarRight);
			PlacePlants(api, source, random, station, -1, station.m_fBarLeft);
		}

		if (m_bRapidSound)
			PlaceSounds(api, source);

		api.EndEditSequence(source);
		m_Obstacles = null;
		PrintFormat("GZ river reaches: placed %1 stones and driftwood (limit %2), %3 plants (limit %4), %5 effects (limit %6)", m_iStones, m_iStonesAllowed, m_iPlants, m_iPlantsAllowed, m_iEffects, m_iEffectsAllowed, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected void SetupObstacles()
	{
		vector from = m_aStations[0].m_vCentre;
		vector to = from;
		foreach (GZ_RiverStation station : m_aStations)
		{
			for (int axis = 0; axis < 3; axis++)
			{
				from[axis] = Math.Min(from[axis], station.m_vCentre[axis]);
				to[axis] = Math.Max(to[axis], station.m_vCentre[axis]);
			}
		}

		m_Obstacles = new SCR_ObstacleDetector();
		m_Obstacles.SetAvoidRoads(true);
		m_Obstacles.SetAvoidTracks(true);
		m_Obstacles.SetAvoidPowerLines(true);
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
	//! \return world position beside the middle of the water; height is the water surface
	protected vector Beside(RandomGenerator random, notnull GZ_RiverStation station, float aside)
	{
		return station.m_vCentre + station.m_vRight * aside + station.m_vFlow * (random.RandFloatXY(-0.5, 0.5) * STEP);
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
	protected bool SpawnStone(WorldEditorAPI api, IEntitySource source, RandomGenerator random, string prefab, vector position, float size, float sink)
	{
		if (m_iStones >= m_iStonesAllowed)
			return false;

		position[1] = api.GetWorld().GetSurfaceY(position[0], position[2]);
		IEntitySource entity = Spawn(api, source, prefab, position, random.RandFloatXY(0, 360), 1, random.RandFloatXY(-8, 8), random.RandFloatXY(-8, 8));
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
		if (longest < 0.02)
		{
			api.DeleteEntity(entity);
			return false;
		}

		float scale = size / longest;
		position[1] = position[1] - (boundsMin[1] + extent[1] * sink) * scale;
		api.SetVariableValue(entity, null, "coords", CoordToLocal(position).ToString(false));
		api.SetVariableValue(entity, null, "scale", scale.ToString());
		m_iStones++;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected string Pick(RandomGenerator random, notnull array<string> prefabs)
	{
		return prefabs[random.RandInt(0, prefabs.Count())];
	}

	//------------------------------------------------------------------------------------------------
	//! Stones in the water. Sizes lean towards the small ones
	protected void PlaceStones(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station)
	{
		float perSquare = 0.02;
		float smallest = 0.15;
		float largest = 0.4;
		if (station.m_iKind == GZ_RiverReachKind.RIFFLE)
		{
			perSquare = 0.16;
			largest = 0.55;
		}
		else if (station.m_iKind == GZ_RiverReachKind.RAPID)
		{
			perSquare = 0.12;
			smallest = 0.25;
			largest = 0.8;
		}

		int cobbles = Chance(random, perSquare * 2 * station.m_fHalfWidth * STEP * m_fStoneAmount);
		for (int i = 0; i < cobbles; i++)
		{
			float dice = random.RandFloat01();
			vector position = Beside(random, station, random.RandFloatXY(-1, 1) * station.m_fHalfWidth);
			SpawnStone(api, source, random, Pick(random, COBBLES), position, Math.Lerp(smallest, largest, dice * dice), random.RandFloatXY(0.1, 0.35));
		}

		if (station.m_iKind != GZ_RiverReachKind.RAPID || random.RandFloat01() > 0.18 * m_fStoneAmount)
			return;

		vector place = Beside(random, station, random.RandFloatXY(-0.7, 0.7) * station.m_fHalfWidth);
		if (!SpawnStone(api, source, random, Pick(random, BOULDERS), place, random.RandFloatXY(0.9, 1.5), 0.25))
			return;

		// foam round the boulder; +Z of the effect is downstream
		if (m_iEffects < m_iEffectsAllowed && random.RandFloat01() < m_fEffectAmount)
		{
			place[1] = station.m_vCentre[1];
			if (Spawn(api, source, FX_ROCK, place, station.m_vFlow.ToYaw(), 1))
				m_iEffects++;
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceEffects(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station)
	{
		if (m_iEffects >= m_iEffectsAllowed || station.m_iKind == GZ_RiverReachKind.POOL)
			return;

		float yaw = station.m_vFlow.ToYaw();
		if (station.m_bRiffleHead && m_fEffectAmount > 0)
		{
			// a broken line of foam where the water leaves the pool; this effect points upstream
			if (Spawn(api, source, FX_RIFFLE, station.m_vCentre, yaw + 180, 1))
				m_iEffects++;

			return;
		}

		string prefab = FX_GENTLE;
		float chance = 0.14;
		if (station.m_iKind == GZ_RiverReachKind.RAPID)
		{
			prefab = FX_ROUGH;
			chance = 0.3;
		}

		if (random.RandFloat01() >= chance * m_fEffectAmount)
			return;

		vector position = Beside(random, station, random.RandFloatXY(-0.55, 0.55) * station.m_fHalfWidth);
		if (Spawn(api, source, prefab, position, yaw + random.RandFloatXY(-8, 8), 1))
			m_iEffects++;
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceBar(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station, int side, float width)
	{
		if (width <= 0)
			return;

		int cobbles = Chance(random, 0.12 * width * STEP * m_fStoneAmount);
		for (int i = 0; i < cobbles; i++)
		{
			// coarse at the water, finer towards the bank
			float out01 = random.RandFloat01();
			vector position = Beside(random, station, side * (station.m_fHalfWidth + out01 * width));
			SpawnStone(api, source, random, Pick(random, COBBLES), position, random.RandFloatXY(0.12, Math.Lerp(0.45, 0.2, out01)), random.RandFloatXY(0.2, 0.45));
		}

		if (random.RandFloat01() >= 0.03 * m_fDriftwoodAmount)
			return;

		vector place = Beside(random, station, side * (station.m_fHalfWidth + random.RandFloatXY(0.3, 0.9) * width));
		place[1] = api.GetWorld().GetSurfaceY(place[0], place[2]);
		if (m_iStones < m_iStonesAllowed && !m_Obstacles.HasObstacle(place))
		{
			// the current leaves wood lying roughly along the river
			if (Spawn(api, source, Pick(random, DRIFTWOOD), place, station.m_vFlow.ToYaw() + random.RandFloatXY(-35, 35), random.RandFloatXY(0.5, 0.9)))
				m_iStones++;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Reeds at the edge of pools, willow bushes at the water, willow trees further up. Colonies with gaps
	protected void PlacePlants(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station, int side, float bar)
	{
		float willow = Colony(station.m_fAlong, side, 1);
		float reed = Colony(station.m_fAlong, side, 2);

		if (station.m_iKind == GZ_RiverReachKind.POOL && reed > 0.55 && willow < 0.6)
		{
			int stems = Chance(random, 1.6 * m_fReedAmount);
			for (int i = 0; i < stems; i++)
			{
				PlacePlant(api, source, random, station, REEDS, side * (station.m_fHalfWidth + random.RandFloatXY(-0.5, 0.6)), 0.6, 35, 0.8, 1.15);
			}
		}

		// young willows stand loosely on gravel bars, the thicket begins behind them
		float edge = station.m_fHalfWidth + bar;
		if (bar > 0 && random.RandFloat01() < 0.05 * m_fWillowAmount)
			PlacePlant(api, source, random, station, WILLOW_BUSHES, side * (station.m_fHalfWidth + random.RandFloatXY(0.4, 1) * bar), 1, 35, 0.45, 0.7);

		if (willow < 0.55)
			return;

		if (random.RandFloat01() < 0.55 * m_fWillowAmount)
			PlacePlant(api, source, random, station, WILLOW_BUSHES, side * (edge + random.RandFloatXY(0.3, 2.5)), 2.5, 42, 0.8, 1.2);

		if (random.RandFloat01() < 0.14 * m_fWillowAmount)
			PlacePlant(api, source, random, station, WILLOW_TREES, side * (edge + random.RandFloatXY(1.5, 6)), 4, 35, 0.8, 1.1);
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] maxHeight highest ground above the water [m]
	//! \param[in] maxSlope steepest ground [deg]
	protected void PlacePlant(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station, notnull array<string> prefabs, float aside, float maxHeight, float maxSlope, float smallest, float largest)
	{
		if (m_iPlants >= m_iPlantsAllowed)
			return;

		BaseWorld world = api.GetWorld();
		vector position = Beside(random, station, aside);
		position[1] = world.GetSurfaceY(position[0], position[2]);
		float above = position[1] - station.m_vCentre[1];
		if (above > maxHeight || above < -0.4)
			return;

		float slopeX = world.GetSurfaceY(position[0] + 0.5, position[2]) - world.GetSurfaceY(position[0] - 0.5, position[2]);
		float slopeZ = world.GetSurfaceY(position[0], position[2] + 0.5) - world.GetSurfaceY(position[0], position[2] - 0.5);
		if (Math.Sqrt(slopeX * slopeX + slopeZ * slopeZ) > Math.Tan(maxSlope * Math.DEG2RAD))
			return;

		if (m_Obstacles.HasObstacle(position + vector.Up * 0.6))
			return;

		if (Spawn(api, source, Pick(random, prefabs), position, random.RandFloatXY(0, 360), random.RandFloatXY(smallest, largest)))
			m_iPlants++;
	}

	//------------------------------------------------------------------------------------------------
	//! Slow noise along one bank, 0..1
	protected float Colony(float along, int side, int species)
	{
		float at = along / COLONY_SIZE + 100;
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

	//------------------------------------------------------------------------------------------------
	protected void PlaceSounds(WorldEditorAPI api, IEntitySource source)
	{
		int start = -1;
		int count = m_aStations.Count();
		for (int i = 0; i <= count; i++)
		{
			bool rapid = i < count && m_aStations[i].m_iKind == GZ_RiverReachKind.RAPID;
			if (rapid && start < 0)
				start = i;

			if (rapid || start < 0)
				continue;

			if ((i - start) * STEP >= 12)
				Spawn(api, source, SOUND, m_aStations[(start + i) / 2].m_vCentre, 0, 1);

			start = -1;
		}
	}

#endif // WORKBENCH
}
