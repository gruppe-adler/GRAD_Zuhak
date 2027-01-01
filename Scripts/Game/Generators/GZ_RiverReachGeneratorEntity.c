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
class GZ_RiverReachGeneratorEntityClass : GZ_StreamGeneratorBaseEntityClass
{
}

//! A stone that breaks the water surface
class GZ_RiverFoam
{
	vector m_vPosition;		// middle of the stone at the water line (world)
	float m_fYaw;
	float m_fPitch;			// downstream
	string m_sPrefab;		// the effect in the stone's size
	float m_fRank;			// the highest get foam first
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
	vector m_vLine;			// the river's own line, at the water surface (world)
	float m_fStrip;			// half width of the river's strip: water can't be wider
}

//! Place this entity as a child of its own spline or polyline, drawn roughly along a stretch of a river that already exists.
//! It finds that river, follows its water from the point nearest to the line's start to the one nearest to its end, and
//! changes neither the river nor the ground.
//! - rapids where the water falls steeply, broken by small pools; pools in bends; riffles and pools in turns elsewhere,
//!   in uneven lengths (see Pool Spacing)
//! - foam only at stones that break the surface, in a size that fits the stone, and only where the water falls in a straight line: bumps would make the card leave the surface
//! - stones, driftwood, willows, reeds and sound by reach; plants in colonies with gaps, so the water stays visible
//! - stones keep clear of bridges and other things that were not placed by this generator
//! - gravel bars where the ground beside the water is already low and flat: inside of bends, and patches on straights
//! With Preview Only ticked it only draws the reaches: blue pool, cyan riffle, white rapid, yellow gravel bar.
//! Category Bed, only on a click: Shape Bed changes the ground and the height of the river's line (see GZ_RiverBed), Restore
//! Bed puts both back. Show Bed draws the planned water edges (green) and depths (dark blue) first.
class GZ_RiverReachGeneratorEntity : GZ_StreamGeneratorBaseEntity
{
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

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Amount of driftwood: along the flood line of gravel bars, at the banks and caught on stones", params: "0 3 0.05", category: "Amounts")]
	protected float m_fDriftwoodAmount;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Share of the stones breaking the surface that get foam, the biggest first", params: "0 1 0.05", category: "Amounts")]
	protected float m_fEffectAmount;

	[Attribute(defvalue: "0.4", uiwidget: UIWidgets.Slider, desc: "Foam only where the current is at least this strong: 1 = middle of the river, 0 = bank. A little above this it is fainter, without splash. 0 = the same foam at every stone", params: "0 1 0.05", category: "Amounts")]
	protected float m_fFoamCurrent;

	[Attribute(defvalue: "1", desc: "One waterfall sound in the middle of every rapid of 12 m or more", category: "Amounts")]
	protected bool m_bRapidSound;

	[Attribute(defvalue: "150", uiwidget: UIWidgets.SpinBox, desc: "Most stones per 100 m of river", params: "0 1000 5", category: "Limits")]
	protected int m_iMaxStones;

	[Attribute(defvalue: "45", uiwidget: UIWidgets.SpinBox, desc: "Most plants per 100 m of river", params: "0 500 5", category: "Limits")]
	protected int m_iMaxPlants;

	[Attribute(defvalue: "25", uiwidget: UIWidgets.SpinBox, desc: "Most foam effects per 100 m of river", params: "0 60 1", category: "Limits")]
	protected int m_iMaxEffects;

#ifdef WORKBENCH

	[Attribute(defvalue: "0", desc: "Draw the planned bed: green = edge of the water, dark blue = depth of the pools", category: "Bed")]
	protected bool m_bShowBed;

	[Attribute(defvalue: "0", desc: "Tick to change the ground and lower the river's points where the water climbs (the box clears itself). Stones and plants are placed again afterwards, unless Preview Only is ticked", category: "Bed")]
	protected bool m_bShapeBed; //!< used as a button, never saved to the layer

	[Attribute(defvalue: "0", desc: "Tick to put ground and river back as they were before Shape Bed (the box clears itself)", category: "Bed")]
	protected bool m_bRestoreBed; //!< used as a button, never saved to the layer

	[Attribute(defvalue: "0.8", uiwidget: UIWidgets.Slider, desc: "Deepest a pool gets; narrow rivers get flatter ones [m]", params: "0.3 2 0.05", category: "Bed")]
	protected float m_fPoolDepth;

	[Attribute(defvalue: "0.18", uiwidget: UIWidgets.Slider, desc: "Depth of the riffles, rapids are a little deeper [m]", params: "0.05 0.6 0.01", category: "Bed")]
	protected float m_fRiffleDepth;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Width of the water compared to now. It never gets wider than the river's own Width", params: "0.5 2.5 0.05", category: "Bed")]
	protected float m_fBedWidth;

	[Attribute(defvalue: "0.25", uiwidget: UIWidgets.Slider, desc: "How much the width changes along the river and how uneven the edges are", params: "0 0.5 0.05", category: "Bed")]
	protected float m_fBedVariation;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Most the ground is lowered anywhere [m]", params: "0.1 3 0.1", category: "Bed")]
	protected float m_fBedMaxCut;

	[Attribute(defvalue: "", desc: "File with the old heights, on the computer that shaped the bed. Filled in by Shape Bed", category: "Bed")]
	protected string m_sBedBackup;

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
	protected static const float FOAM_MIN = 0.15;			//!< [m] stones narrower than this at the water line get no foam
	protected static const float FOAM_CALM = 0.3;			//!< current this much above Foam Current gets the weak foam
	protected static const float FOAM_FLAT = 0.05;			//!< [m] most the water may leave a straight line under a wake card
	protected static const float DEFAULT_OFFSET_UP = 0.139;	//!< [m] water above the river's line in the game's river prefab
	protected static const float STONE_CLEAR = 2;				//!< [m] stones keep this much room from things they did not place, like bridges

	protected static const string SOUND = "{F70A3289977E44EA}Prefabs/Sounds/Sources/SoundSource_WaterFall_Medium.et";
	protected static const float FOAM_TURN = 6;				//!< [degrees] the wakes point this much to either side, so that no two look the same
	//! Foam and splash for stones of different width at the water line, FX_STONE_WIDTHS [m]
	protected static const ref array<string> FX_STONES = {
		"{6A4B090353553968}Prefabs/Particles/Water/GZ_Rapids_Stone_018.et",
		"{6A4BBCC9F1582456}Prefabs/Particles/Water/GZ_Rapids_Stone_025.et",
		"{6A4B10100CE4FDFD}Prefabs/Particles/Water/GZ_Rapids_Stone_S.et",
		"{6A4BC1E3DC25A4FD}Prefabs/Particles/Water/GZ_Rapids_Stone_048.et",
		"{6A4BA0D62C4830EC}Prefabs/Particles/Water/GZ_Rapids_Stone_M.et",
		"{6A4B6BAED140D9DC}Prefabs/Particles/Water/GZ_Rapids_Stone_082.et",
		"{6A4B186A4B2DA04D}Prefabs/Particles/Water/GZ_Rapids_Stone_L.et",
		"{6A4BEA421A447257}Prefabs/Particles/Water/GZ_Rapids_Stone_122.et",
		"{6A4BEBF4236D6C87}Prefabs/Particles/Water/GZ_Rapids_Stone_XL.et",
		"{6A4B3D253A5C8FDD}Prefabs/Particles/Water/GZ_Rapids_Stone_185.et",
		"{6A4BFBBF89D1ACED}Prefabs/Particles/Water/GZ_Rapids_Stone_230.et"
	};

	//! The same sizes for weak current: fainter, no splash
	protected static const ref array<string> FX_STONES_CALM = {
		"{6A4B4BDEE8C50F9E}Prefabs/Particles/Water/GZ_Rapids_Stone_018_Calm.et",
		"{6A4B51A6B49112A0}Prefabs/Particles/Water/GZ_Rapids_Stone_025_Calm.et",
		"{6A4B707762A40141}Prefabs/Particles/Water/GZ_Rapids_Stone_S_Calm.et",
		"{6A4BADF72381920B}Prefabs/Particles/Water/GZ_Rapids_Stone_048_Calm.et",
		"{6A4B1475FB47CC50}Prefabs/Particles/Water/GZ_Rapids_Stone_M_Calm.et",
		"{6A4B22E54991EF2A}Prefabs/Particles/Water/GZ_Rapids_Stone_082_Calm.et",
		"{6A4B030EEF045CF1}Prefabs/Particles/Water/GZ_Rapids_Stone_L_Calm.et",
		"{6A4BF449069844A1}Prefabs/Particles/Water/GZ_Rapids_Stone_122_Calm.et",
		"{6A4B6D734F25E6DC}Prefabs/Particles/Water/GZ_Rapids_Stone_XL_Calm.et",
		"{6A4B870AFB98B92B}Prefabs/Particles/Water/GZ_Rapids_Stone_185_Calm.et",
		"{6A4BAC9F23219A1B}Prefabs/Particles/Water/GZ_Rapids_Stone_230_Calm.et"
	};

	protected static const ref array<float> FX_STONE_WIDTHS = {0.18, 0.25, 0.35, 0.48, 0.65, 0.82, 1, 1.22, 1.5, 1.85, 2.3};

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

	// the bleached versions, washed and dried for years
	protected static const ref array<string> DRIFTWOOD_DRY = {
		"{7059E4252BF5A0E1}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_01_dry.et",
		"{C28EA6CE74579379}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_02_dry.et",
		"{ACC3989741367DF1}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_03_dry.et",
		"{E5D0C2F362F9C2DA}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_04_dry.et",
		"{8B9DFCAA57982C52}Prefabs/Vegetation/Tree/Debris/T_trunk_debris_05_dry.et"
	};

	protected static const ref array<string> DRIFT_BRANCHES = {
		"{316C84B0306B198C}Prefabs/Vegetation/Plant/c_branches_debris_large_01.et",
		"{3D7FB651C9C11CCA}Prefabs/Vegetation/Plant/c_branches_debris_sparse_01.et"
	};

	protected static const float DRIFT_PER_HUNDRED = 14;	//!< most pieces per 100 m at Driftwood Amount 1

	protected ref array<ref GZ_RiverStation> m_aStations;
	protected ref array<ShapeEntity> m_aNearShapes;
	// the river found by ReadRiver
	protected ShapeEntity m_RiverShape;
	protected ref array<vector> m_aRiverPath;
	protected float m_fRiverFrom;		//!< along the river's line
	protected float m_fRiverTo;
	protected bool m_bRiverReversed;	//!< the water moves in the order of the line's points

	protected static bool s_bShaping;	//!< moving the river's points makes the generators on it run

	protected ref array<ref GZ_RiverFoam> m_aFoam;
	protected int m_iEffects;
	protected int m_iEffectsAllowed;
	protected int m_iCalmStones;		//!< stones with weak foam
	protected int m_iSlackStones;		//!< stones without foam because the water hardly moves there
	protected int m_iBumpyStones;		//!< stones without foam because the water surface is bumpy there
	protected ref SCR_ObstacleDetector m_StoneObstacles;	//!< with STONE_CLEAR of room, unlike the tight plant checks
	protected int m_iCrowdedStones;		//!< stones left out because something stands there already, like a bridge

	//------------------------------------------------------------------------------------------------
	protected override string Label()
	{
		return "GZ river reaches";
	}

	//------------------------------------------------------------------------------------------------
	protected override bool Measure(WorldEditorAPI api)
	{
		if (!ReadRiver(api))
			return false;

		Classify();
		FindBars(api.GetWorld());
		return true;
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
		m_RiverShape = foundShape;
		m_aRiverPath = path;
		m_fRiverFrom = startAt;
		m_fRiverTo = endAt;
		m_bRiverReversed = reverseFlow;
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
			station.m_vLine = position;
			station.m_fStrip = 0.5 * width;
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
			BaseContainerList dataSources = null;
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
			vector part = Vector(places[i][0], 0, places[i][2]) - from;
			float lengthSq = part.LengthSq();
			if (lengthSq < 0.000001)
				continue;

			// not Math3D.PointLineSegmentDistance: it returned an invalid number here, where the positions lie on the line itself
			float share = Math.Clamp(vector.Dot(part, flat - from) / lengthSq, 0, 1);
			vector miss = flat - from - part * share;
			float distance = miss.Length();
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
	protected override void Run()
	{
		if (!s_bShaping)
			super.Run();
	}

	//------------------------------------------------------------------------------------------------
	protected override bool OnButton(WorldEditorAPI api, IEntitySource source, string key)
	{
		if (key == "m_sBedBackup")
			return true;

		if (key != "m_bShapeBed" && key != "m_bRestoreBed")
			return false;

		source.ClearVariable(key);
		BaseContainerTools.WriteToInstance(this, source);
		if (s_bShaping)
			return true;

		s_bShaping = true;
		bool done;
		if (key == "m_bShapeBed")
			done = ShapeBed(api, source);
		else
			done = RestoreBed(api, source);

		s_bShaping = false;
		if (done)
			Run();

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_RiverBed PlanBed()
	{
		GZ_RiverBed bed = new GZ_RiverBed();
		bed.m_iSeed = m_iSeed;
		bed.m_fMaxCut = m_fBedMaxCut;
		array<vector> middles = {};
		array<float> strips = {};
		foreach (GZ_RiverStation station : m_aStations)
		{
			middles.Insert(station.m_vLine);
			strips.Insert(station.m_fStrip);
		}

		bed.Plan(m_aStations, middles, strips, STEP, m_fPoolDepth, m_fRiffleDepth, m_fBedWidth, m_fBedVariation);
		return bed;
	}

	//------------------------------------------------------------------------------------------------
	//! \return true if the ground has its new shape and can be read back
	protected bool ShapeBed(WorldEditorAPI api, IEntitySource source)
	{
		if (!m_sBedBackup.IsEmpty())
		{
			Print("GZ river bed: this stretch is already shaped. Tick Restore Bed first, then Shape Bed again", LogLevel.WARNING);
			return false;
		}

		if (!Measure(api))
			return false;

		GZ_RiverBed bed = PlanBed();
		array<int> indices = {};
		array<float> changes = {};
		array<string> lines = {};
		WaterChanges(bed, indices, changes);
		foreach (int i, int index : indices)
		{
			lines.Insert(string.Format("P %1 %2", index, changes[i]));
		}

		if (!bed.Write(api, lines))
			return false;

		MovePoints(api, indices, changes, 1);
		api.SetVariableValue(source, null, "m_sBedBackup", bed.m_sBackup);
		m_sBedBackup = bed.m_sBackup;
		PrintFormat("GZ river bed: %1 places changed, %2 cubic metres dug out (at most %3 m deep), %4 filled in (at most %5 m)", bed.m_iCells, bed.m_fCut, bed.m_fDeepestCut, bed.m_fFill, bed.m_fHighestFill, level: LogLevel.NORMAL);
		PrintFormat("GZ river bed: height of %1 river points changed. Old heights: %2", indices.Count(), bed.m_sBackup, level: LogLevel.NORMAL);

		// is the new ground there already? Stones must not be put on the old one
		float worst;
		for (int s = 10; s < bed.m_aStations.Count() - 10; s += 5)
		{
			GZ_RiverBedStation station = bed.m_aStations[s];
			vector deepest = station.m_vCentre + station.m_vRight * (station.m_fDeepest * 0.5 * (station.m_fRight + station.m_fLeft));
			worst = Math.Max(worst, api.GetTerrainSurfaceY(deepest[0], deepest[2]) - station.m_vCentre[1]);
		}

		if (worst > 0)
		{
			PrintFormat("GZ river bed: the ground still reads up to %1 m above the water. Look at it, then tick Regenerate for the stones", worst, level: LogLevel.WARNING);
			return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool RestoreBed(WorldEditorAPI api, IEntitySource source)
	{
		if (m_sBedBackup.IsEmpty())
		{
			Print("GZ river bed: nothing to put back, Shape Bed was not used here", LogLevel.WARNING);
			return false;
		}

		if (!ReadRiver(api))
			return false;

		array<string> lines = {};
		GZ_RiverBed bed = new GZ_RiverBed();
		if (!bed.Restore(api, m_sBedBackup, m_aStations[m_aStations.Count() / 2].m_vCentre, lines))
			return false;

		array<int> indices = {};
		array<float> changes = {};
		foreach (string line : lines)
		{
			array<string> parts = {};
			line.Split(" ", parts, true);
			if (parts.Count() != 3 || parts[0] != "P")
				continue;

			indices.Insert(parts[1].ToInt());
			changes.Insert(parts[2].ToFloat());
		}

		MovePoints(api, indices, changes, -1);
		source.ClearVariable("m_sBedBackup");
		m_sBedBackup = string.Empty;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Which points of the river's line have to move up or down for the planned water surface
	protected void WaterChanges(notnull GZ_RiverBed bed, notnull array<int> indices, notnull array<float> changes)
	{
		array<vector> anchors = {};
		m_RiverShape.GetPointsPositions(anchors);
		int last = bed.m_aStations.Count() - 1;
		foreach (int i, vector anchor : anchors)
		{
			float distance;
			float along = Nearest(m_aRiverPath, m_RiverShape.CoordToParent(anchor), distance);
			if (along < m_fRiverFrom || along > m_fRiverTo)
				continue;

			float at = (along - m_fRiverFrom) / STEP;
			if (!m_bRiverReversed)
				at = (m_fRiverTo - along) / STEP;

			GZ_RiverBedStation station = bed.m_aStations[Math.ClampInt(Math.Round(at), 0, last)];
			float change = station.m_vCentre[1] - station.m_fOldWater;
			if (Math.AbsFloat(change) < 0.005)
				continue;

			indices.Insert(i);
			changes.Insert(change);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void MovePoints(WorldEditorAPI api, notnull array<int> indices, notnull array<float> changes, float share)
	{
		IEntitySource shapeSource = api.EntityToSource(m_RiverShape);
		BaseContainerList points = shapeSource.GetObjectArray("Points");
		foreach (int i, int index : indices)
		{
			if (!points || index >= points.Count())
				continue;

			vector position;
			points.Get(index).Get("Position", position);
			position[1] = position[1] + share * changes[i];
			api.SetVariableValue(shapeSource, { new ContainerIdPathEntry("Points", index) }, "Position", string.Format("%1 %2 %3", position[0], position[1], position[2]));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawBed()
	{
		GZ_RiverBed bed = PlanBed();
		int edge = ARGB(255, 60, 255, 60);
		int deep = ARGB(255, 20, 40, 160);
		vector up = vector.Up * 0.2;
		float climbs;
		for (int i = 1, count = bed.m_aStations.Count(); i < count; i++)
		{
			GZ_RiverBedStation from = bed.m_aStations[i - 1];
			GZ_RiverBedStation to = bed.m_aStations[i];
			m_PreviewShapes.AddLine(from.m_vCentre + from.m_vRight * from.m_fRight + up, to.m_vCentre + to.m_vRight * to.m_fRight + up, edge);
			m_PreviewShapes.AddLine(from.m_vCentre - from.m_vRight * from.m_fLeft + up, to.m_vCentre - to.m_vRight * to.m_fLeft + up, edge);
			vector deepest = to.m_vCentre + to.m_vRight * (to.m_fDeepest * 0.5 * (to.m_fRight + to.m_fLeft));
			m_PreviewShapes.AddLine(deepest + up, deepest - vector.Up * to.m_fDepth, deep);
			climbs = Math.Max(climbs, Math.AbsFloat(to.m_vCentre[1] - to.m_fOldWater));
		}

		PrintFormat("GZ river bed: planned, not done. The water line would move by up to %1 m", climbs, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected override void DrawPreview()
	{
		if (m_bShowBed)
			DrawBed();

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
	protected override void Report()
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
	protected override void Dress(WorldEditorAPI api)
	{
		IEntitySource source = api.EntityToSource(this);
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed);

		m_mBoundsMin = new map<string, vector>();
		m_mBoundsMax = new map<string, vector>();
		m_iStones = 0;
		m_iPlants = 0;
		m_iEffects = 0;
		m_iCalmStones = 0;
		m_iSlackStones = 0;
		m_iBumpyStones = 0;
		m_iCrowdedStones = 0;
		m_aFoam = {};
		float hundreds = m_aStations[m_aStations.Count() - 1].m_fAlong * 0.01;
		m_iStonesAllowed = Math.Ceil(m_iMaxStones * hundreds);
		m_iPlantsAllowed = Math.Ceil(m_iMaxPlants * hundreds);
		m_iEffectsAllowed = Math.Ceil(m_iMaxEffects * hundreds);

		vector from = m_aStations[0].m_vCentre;
		vector to = from;
		foreach (GZ_RiverStation corner : m_aStations)
		{
			for (int axis = 0; axis < 3; axis++)
			{
				from[axis] = Math.Min(from[axis], corner.m_vCentre[axis]);
				to[axis] = Math.Max(to[axis], corner.m_vCentre[axis]);
			}
		}

		api.BeginEditSequence(source);
		DeleteAllChildren();
		SetupObstacles(from, to, false);

		// stones keep more room around things that were not placed by this generator, like bridges standing in the river
		m_StoneObstacles = new SCR_ObstacleDetector();
		m_StoneObstacles.SetAvoidObjects(true);
		m_StoneObstacles.SetAvoidObjectsDetectionRadius(STONE_CLEAR);
		m_StoneObstacles.SetAvoidObjectsDetectionHeight(4);
		m_StoneObstacles.RefreshObstaclesByAABB(from - Vector(30, 30, 30), to + Vector(30, 30, 30));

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

			PlaceStones(api, source, random, station);
			PlaceBar(api, source, random, station, 1, station.m_fBarRight);
			PlaceBar(api, source, random, station, -1, station.m_fBarLeft);
			PlacePlants(api, source, random, station, 1, station.m_fBarRight);
			PlacePlants(api, source, random, station, -1, station.m_fBarLeft);
		}

		int wood = PlaceDriftwood(api, source);
		int breaking = m_aFoam.Count();
		PlaceFoam(api, source);
		if (m_bRapidSound)
			PlaceSounds(api, source);

		api.EndEditSequence(source);
		m_Obstacles = null;
		m_StoneObstacles = null;
		PrintFormat("GZ river reaches: placed %1 stones and driftwood (limit %2), %3 plants (limit %4), %5 foam effects (limit %6) for %7 stones that break the surface in moving water; %8 more left out at bridges and other obstacles", m_iStones, m_iStonesAllowed, m_iPlants, m_iPlantsAllowed, m_iEffects, m_iEffectsAllowed, breaking, m_iCrowdedStones, level: LogLevel.NORMAL);
		PrintFormat("GZ river reaches: %1 pieces of driftwood washed up besides", wood, level: LogLevel.NORMAL);
		PrintFormat("GZ river reaches: weak foam at %1 of these stones; %2 more got none, the current there is below %3 (Foam Current); %4 more on bumpy water", m_iCalmStones, m_iSlackStones, m_fFoamCurrent, m_iBumpyStones, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	//! \return world position beside the middle of the water; height is the water surface
	protected vector Beside(RandomGenerator random, notnull GZ_RiverStation station, float aside)
	{
		return station.m_vCentre + station.m_vRight * aside + station.m_vFlow * (random.RandFloatXY(-0.5, 0.5) * STEP);
	}

	//------------------------------------------------------------------------------------------------
	//! Collects an entity and all its children, so that nothing this generator placed counts as an obstacle
	protected void OwnFamily(notnull IEntity entity, notnull array<IEntity> own)
	{
		own.Insert(entity);
		IEntity child = entity.GetChildren();
		while (child)
		{
			OwnFamily(child, own);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \return everything this generator has placed so far, and the generator itself
	protected array<IEntity> OwnPlaced()
	{
		array<IEntity> own = {};
		OwnFamily(this, own);
		return own;
	}

	//------------------------------------------------------------------------------------------------
	//! A stone in the water; if it breaks the surface it is noted for foam
	protected bool SpawnWaterStone(WorldEditorAPI api, IEntitySource source, RandomGenerator random, string prefab, vector position, float size, float sink, notnull GZ_RiverStation station, float rise = 0)
	{
		// no stones where things stand that this generator did not place, like bridges: their posts reach into the water
		if (m_StoneObstacles.HasObstacle(position, OwnPlaced()))
		{
			m_iCrowdedStones++;
			return false;
		}

		float depth = Math.Max(station.m_vCentre[1] - api.GetWorld().GetSurfaceY(position[0], position[2]), 0);
		if (!SpawnStone(api, source, random, prefab, position, size, sink, depth, rise))
			return false;

		if (depth > 0.03)
			NoteFoam(station);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Remembers the last stone if it stands out of the water, with its outline there
	protected void NoteFoam(notnull GZ_RiverStation station)
	{
		float foot = m_vStonePosition[1] + m_vStoneMiddle[1] - 0.5 * m_vStoneExtent[1];
		float height = (WaterHeight(m_vStonePosition, station) - foot) / m_vStoneExtent[1];
		if (height <= 0 || (1 - height) * m_vStoneExtent[1] < 0.03)
			return;

		float flowYaw = station.m_vFlow.ToYaw();
		float longest = Math.Max(m_vStoneExtent[0], m_vStoneExtent[2]);
		vector middle;
		float across;
		float halfAlong;
		if (!GZ_StoneOutline.Cut(m_sStonePrefab, height, flowYaw - m_fStoneYaw, middle, across, halfAlong))
		{
			float share = Math.Max(2 * height - 1, 0);
			across = 0.5 * Math.Sqrt(1 - share * share);
			halfAlong = across;
		}

		middle = middle * longest;
		middle[0] = middle[0] + m_vStoneMiddle[0];
		middle[2] = middle[2] + m_vStoneMiddle[2];
		halfAlong = halfAlong * longest;
		float width = 2 * across * longest;
		if (width < FOAM_MIN || station.m_iKind == GZ_RiverReachKind.POOL)
			return; // calm water leaves no foam

		if (!SmoothWater(station, m_vStonePosition, width))
		{
			m_iBumpyStones++;
			return; // bumpy water there: the card would float above it or cut into it
		}

		GZ_RiverFoam foam = new GZ_RiverFoam();
		int best = 0;
		foreach (int i, float effectWidth : FX_STONE_WIDTHS)
		{
			if (Math.AbsFloat(effectWidth - width) < Math.AbsFloat(FX_STONE_WIDTHS[best] - width))
				best = i;
		}

		float builtFor = FX_STONE_WIDTHS[best];
		foam.m_sPrefab = FX_STONES[best];

		// where the foam trails off counts too: it must not end up on the bank
		float current = Math.Min(CurrentAt(m_vStonePosition, station), CurrentAt(m_vStonePosition + station.m_vFlow * (2 * builtFor), station));
		if (current < m_fFoamCurrent)
		{
			m_iSlackStones++;
			return;
		}

		if (m_fFoamCurrent > 0 && current < m_fFoamCurrent + FOAM_CALM)
		{
			foam.m_sPrefab = FX_STONES_CALM[best];
			m_iCalmStones++;
		}

		// the splash of the effect lies half its size upstream: moved so that it touches the stone's face
		float sine = Math.Sin(m_fStoneYaw * Math.DEG2RAD);
		float cosine = Math.Cos(m_fStoneYaw * Math.DEG2RAD);
		vector place = m_vStonePosition + Vector(middle[0] * cosine + middle[2] * sine, 0, middle[2] * cosine - middle[0] * sine);
		place = place - station.m_vFlow * (0.95 * halfAlong - 0.5 * builtFor);
		place[1] = WaterHeight(place, station);
		foam.m_vPosition = place;
		float reach = 4 * builtFor;
		// the wake lies on the sloping water: downstream is lower, so the pitch is negative on the way down
		foam.m_fPitch = Math.Atan2(WaterHeight(place + station.m_vFlow * reach, station) - place[1], reach) * Math.RAD2DEG;
		foam.m_fYaw = flowYaw + FOAM_TURN * (2 * Hash(m_aFoam.Count(), 91) - 1); // not from the random generator: the stones keep their places
		foam.m_fRank = width * (0.5 + 0.5 * current);
		if (station.m_iKind == GZ_RiverReachKind.RAPID)
			foam.m_fRank = 1.5 * foam.m_fRank;

		m_aFoam.Insert(foam);
	}

	//------------------------------------------------------------------------------------------------
	//! The wake is a flat card, so the water has to fall in a straight line under its whole length (the stone lies
	//! 1.7 widths upstream of the card's middle, see wake()). Bumps in the river's line make the card float above
	//! the water or cut into it, so stones on bumpy water get no foam at all.
	//! \return true if the water surface stays close to one straight line under the card
	protected bool SmoothWater(notnull GZ_RiverStation station, vector position, float width)
	{
		vector flow = station.m_vFlow;
		float back = WaterHeight(position - flow * (0.7 * width), station);		// the card's upstream end
		float front = WaterHeight(position + flow * (4.1 * width), station);		// and its downstream end
		if (front > back + 0.01)
			return false; // the water climbs towards the card's end: a bump

		float slope = (back - front) / (4.8 * width);
		for (int at = 1; at <= 3; at++)
		{
			float height = WaterHeight(position + flow * (at * width), station);
			float straight = back - slope * (at * width + 0.7 * width);
			if (Math.AbsFloat(height - straight) > FOAM_FLAT)
				return false; // the water leaves the straight line between the card's ends
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Stones in the water: a few loose ones on the bed, groups that break the surface, and a broken row of stones where
	//! a riffle or rapid begins
	protected void PlaceStones(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station)
	{
		float perSquare = 0.015;
		float largest = 0.35;
		float groups = 0;
		float highest = 0.12;
		if (station.m_iKind == GZ_RiverReachKind.RIFFLE)
		{
			perSquare = 0.05;
			groups = 0.3;
		}
		else if (station.m_iKind == GZ_RiverReachKind.RAPID)
		{
			perSquare = 0.05;
			largest = 0.5;
			groups = 0.45;
			highest = 0.28;
		}

		int loose = Chance(random, perSquare * 2 * station.m_fHalfWidth * STEP * m_fStoneAmount);
		for (int i = 0; i < loose; i++)
		{
			float dice = random.RandFloat01();
			vector position = Beside(random, station, random.RandFloatXY(-1, 1) * station.m_fHalfWidth);
			SpawnWaterStone(api, source, random, Pick(random, COBBLES), position, Math.Lerp(0.15, largest, dice * dice), random.RandFloatXY(0.1, 0.35), station);
		}

		int groupCount = Chance(random, groups * m_fStoneAmount);
		for (int j = 0; j < groupCount; j++)
		{
			PlaceGroup(api, source, random, station, random.RandFloatXY(-0.8, 0.8) * station.m_fHalfWidth, highest);
		}

		if (station.m_bRiffleHead && m_fStoneAmount > 0)
		{
			float at = -random.RandFloatXY(0.4, 0.9) * station.m_fHalfWidth;
			float end = random.RandFloatXY(0.4, 0.9) * station.m_fHalfWidth;
			while (at < end)
			{
				vector place = Beside(random, station, at);
				SpawnWaterStone(api, source, random, PickStanding(random, COBBLES), place, random.RandFloatXY(0.25, 0.5), 0.2, station, random.RandFloatXY(0.04, highest));
				at += random.RandFloatXY(0.6, 2.4) / Math.Max(m_fStoneAmount, 0.2);
			}
		}

		if (station.m_iKind == GZ_RiverReachKind.RAPID && random.RandFloat01() < 0.18 * m_fStoneAmount)
		{
			vector boulder = Beside(random, station, random.RandFloatXY(-0.7, 0.7) * station.m_fHalfWidth);
			SpawnWaterStone(api, source, random, Pick(random, BOULDERS), boulder, random.RandFloatXY(0.9, 1.5), 0.25, station, 0.15);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! One stone that stands out of the water with smaller ones caught around and behind it
	protected void PlaceGroup(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station, float aside, float highest)
	{
		vector middle = Beside(random, station, aside);
		if (!SpawnWaterStone(api, source, random, PickStanding(random, COBBLES), middle, random.RandFloatXY(0.3, 0.6), 0.2, station, random.RandFloatXY(0.06, highest)))
			return;

		int count = random.RandInt(1, 5);
		for (int i = 0; i < count; i++)
		{
			vector position = middle + station.m_vRight * random.RandFloatXY(-0.8, 0.8) + station.m_vFlow * random.RandFloatXY(-0.3, 1.3);
			float rise = 0;
			if (random.RandFloat01() < 0.3)
				rise = random.RandFloatXY(0.03, 0.5 * highest);

			SpawnWaterStone(api, source, random, PickStanding(random, COBBLES), position, random.RandFloatXY(0.15, 0.32), 0.2, station, rise);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Water surface at a place near a station; in rapids it differs noticeably between two stations
	protected float WaterHeight(vector position, notnull GZ_RiverStation station)
	{
		vector away = position - station.m_vCentre;
		away[1] = 0;
		float at = Math.Clamp((station.m_fAlong + vector.Dot(away, station.m_vFlow)) / STEP, 0, m_aStations.Count() - 1);
		int above = Math.Min(Math.Floor(at), m_aStations.Count() - 2);
		return Math.Lerp(m_aStations[above].m_vCentre[1], m_aStations[above + 1].m_vCentre[1], at - above);
	}

	//------------------------------------------------------------------------------------------------
	//! Rough strength of the current: water is fastest in the middle and where it is deep, and nearly stands at the banks
	//! \return 1 in the middle at full depth, 0 at the edge of the water
	protected float CurrentAt(vector position, notnull GZ_RiverStation station)
	{
		vector away = position - station.m_vCentre;
		away[1] = 0;
		int at = Math.Round((station.m_fAlong + vector.Dot(away, station.m_vFlow)) / STEP);
		GZ_RiverStation there = m_aStations[Math.ClampInt(at, 0, m_aStations.Count() - 1)];
		if (there.m_fHalfWidth <= 0 || there.m_fDepth <= 0)
			return 0;

		away = position - there.m_vCentre;
		away[1] = 0;
		float aside = Math.Clamp(vector.Dot(away, there.m_vRight) / there.m_fHalfWidth, -1, 1);
		float depth = Math.Clamp((WaterHeight(position, there) - GetWorld().GetSurfaceY(position[0], position[2])) / there.m_fDepth, 0, 1);
		return (1 - aside * aside) * Math.Pow(depth, 0.67);
	}

	//------------------------------------------------------------------------------------------------
	//! Foam at the stones that break the surface, nowhere else. +Z of these effects is downstream: the splash is on
	//! the upstream face, the foam behind the stone
	protected void PlaceFoam(WorldEditorAPI api, IEntitySource source)
	{
		int wanted = Math.Min(m_iEffectsAllowed, Math.Ceil(m_aFoam.Count() * m_fEffectAmount));
		while (m_iEffects < wanted && !m_aFoam.IsEmpty())
		{
			int first = 0;
			foreach (int i, GZ_RiverFoam candidate : m_aFoam)
			{
				if (candidate.m_fRank > m_aFoam[first].m_fRank)
					first = i;
			}

			GZ_RiverFoam foam = m_aFoam[first];
			if (!Spawn(api, source, foam.m_sPrefab, foam.m_vPosition, foam.m_fYaw, 1, foam.m_fPitch))
				break;

			m_iEffects++;
			m_aFoam.Remove(first);
		}

		m_aFoam = null;
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceBar(WorldEditorAPI api, IEntitySource source, RandomGenerator random, notnull GZ_RiverStation station, int side, float width)
	{
		if (width <= 0)
			return;

		int cobbles = Chance(random, 0.2 * width * STEP * m_fStoneAmount);
		for (int i = 0; i < cobbles; i++)
		{
			// coarse at the water, finer towards the bank
			float out01 = random.RandFloat01() * random.RandFloat01();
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
	//! Wood the floods left: in heaps along the upper edge of gravel bars, now and then at a bank, and caught crosswise on the
	//! upstream side of stones. Uses its own random numbers, so stones and plants keep their places when the amount changes
	//! \return number of pieces
	protected int PlaceDriftwood(WorldEditorAPI api, IEntitySource source)
	{
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed + 7717);
		float length = m_aStations[m_aStations.Count() - 1].m_fAlong;
		int allowed = Math.Ceil(DRIFT_PER_HUNDRED * m_fDriftwoodAmount * length * 0.01);
		int placed = 0;

		foreach (GZ_RiverFoam stone : m_aFoam)
		{
			if (placed * 3 >= allowed) // the rest is for the banks
				break;

			if (random.RandFloat01() >= 0.1 * m_fDriftwoodAmount)
				continue;

			vector caught = stone.m_vPosition;
			if (SpawnWood(api, source, random, Pick(random, DRIFTWOOD_DRY), caught, stone.m_fYaw + 90 + random.RandFloatXY(-30, 30), random.RandFloatXY(0.9, 2), 0.55))
				placed++;
		}

		for (int i = 0, count = m_aStations.Count(); i < count && placed < allowed; i++)
		{
			// every part of the stretch gets its share, however long it is
			GZ_RiverStation station = m_aStations[(i * 37 + 11) % count];
			if (count % 37 == 0)
				station = m_aStations[i];

			if (station.m_fHalfWidth <= 0)
				continue;

			for (int side = -1; side <= 1; side += 2)
			{
				float bar = station.m_fBarRight;
				if (side < 0)
					bar = station.m_fBarLeft;

				float heap = Colony(station.m_fAlong, side, 5, 12);
				float wanted = 0.02;
				float out01 = random.RandFloatXY(0.1, 0.8);
				if (bar > 0.5)
				{
					wanted = 0.06;
					out01 = random.RandFloatXY(0.55, 0.95) * bar;
					if (heap > 0.6)
						wanted = 0.9;
				}

				int pieces = Chance(random, wanted * m_fDriftwoodAmount);
				for (int n = 0; n < pieces; n++)
				{
					vector place = Beside(random, station, side * (station.m_fHalfWidth + out01 + random.RandFloatXY(-0.4, 0.4)));
					place[1] = api.GetWorld().GetSurfaceY(place[0], place[2]);
					if (place[1] - station.m_vCentre[1] > 1.5 || m_Obstacles.HasObstacle(place))
						continue; // floods don't reach that high

					float yaw = station.m_vFlow.ToYaw() + random.RandFloatXY(-35, 35);
					bool done;
					if (random.RandFloat01() < 0.4)
						done = SpawnWood(api, source, random, Pick(random, DRIFT_BRANCHES), place, yaw, random.RandFloatXY(1, 1.8), 0.1);
					else
						done = SpawnWood(api, source, random, Pick(random, DRIFTWOOD_DRY), place, yaw, random.RandFloatXY(1, 3.2), 0.2);

					if (done)
						placed++;
				}
			}
		}

		return placed;
	}

	//------------------------------------------------------------------------------------------------
	//! A piece of wood lying on its long side
	//! \param[in] position world, on the ground or at the water line
	//! \param[in] yaw direction of its length [deg]
	//! \param[in] size its length [m]
	//! \param[in] sink share of its thickness below the position
	protected bool SpawnWood(WorldEditorAPI api, IEntitySource source, RandomGenerator random, string prefab, vector position, float yaw, float size, float sink)
	{
		IEntitySource entity = Spawn(api, source, prefab, position, yaw, 1);
		if (!entity)
			return false;

		vector boundsMin;
		vector boundsMax;
		IEntity instance = api.SourceToEntity(entity);
		if (instance)
			instance.GetBounds(boundsMin, boundsMax);

		vector extent = boundsMax - boundsMin;
		float longest = Math.Max(extent[0], extent[2]);
		if (longest < 0.1)
		{
			api.DeleteEntity(entity);
			return false;
		}

		if (extent[0] > extent[2])
			yaw += 90;

		float scale = size / longest;
		position[1] = position[1] - (boundsMin[1] + extent[1] * sink) * scale;
		api.SetVariableValue(entity, null, "coords", CoordToLocal(position).ToString(false));
		api.SetVariableValue(entity, null, "scale", scale.ToString());
		api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", random.RandFloatXY(-4, 4), yaw - GetYawPitchRoll()[0], random.RandFloatXY(-6, 6)));
		return true;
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
