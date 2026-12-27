[EntityEditorProps(category: "GameScripted/Generators", description: "Poplar forest: the closer the trees stand, the longer their bare stems", dynamicBox: true, visible: false)]
class GZ_PoplarForestGeneratorEntityClass : SCR_AreaGeneratorBaseEntityClass
{
}

//! Where one planted tree top is, as a stack of discs
class GZ_PoplarCrown
{
	vector m_vFoot;
	float m_fLeanX;                  //!< trunk metres sideways per metre of height
	float m_fLeanZ;
	float m_fFrom;                   //!< world height of the lowest and highest leaves
	float m_fTo;
	float m_fReach;                  //!< farthest a leaf is from the foot, seen from above
	ref array<vector> m_aDiscs = {}; //!< bottom to top: world x, radius, world z
}

//! Place this entity as a child of a PolylineShapeEntity or SplineShapeEntity; the shape is read as closed.
//! 1. Some patches are set aside as clearings. Gently winding tree lines and tight clusters of trunks go in first,
//!    then the rest is scattered so that the forest has denser and looser parts.
//! 2. Every trunk measures how close its nearest neighbours stand.
//! 3. The closer they stand, the more bare stem and the less crown its poplar gets. Trees at the edge and in gaps
//!    have fewer near neighbours, so they keep full, low crowns without any extra rule.
//! 4. A trunk with close neighbours on one side only stands on the rim of a clump: it is turned so that its curve
//!    points away from them, and mostly gets a model that sweeps outwards and has few twigs towards the clump.
//!    In the clusters of step 1 every trunk outside the middle counts as rim and leans away from the cluster's centre,
//!    in the tree lines the trunks lean out to either side and at both ends. Rim trunks are also tilted that way.
//! Tree tops avoid each other: each tree is tried against its neighbours' tops (size, lean and bend of the model) and
//! gets another size or lean until it fits; where none fits, the trunk is left out. Rim trees keep leaning outwards.
//! With 'Line only' the shape is not an area: one tree line is planted along it.
class GZ_PoplarForestGeneratorEntity : SCR_AreaGeneratorBaseEntity
{
	[Attribute(defvalue: "1", desc: "Keep out of the water: nothing is planted where the ground lies under a river, however wide it is. (Avoid Rivers only keeps the river's Clearance from its middle line)", category: "Obstacles")]
	protected bool m_bAvoidWater;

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

	[Attribute(defvalue: "10", uiwidget: UIWidgets.Slider, desc: "Tight clusters of trunks per hectare, on top of the scattered trees. 0 = none", params: "0 60 1", category: "Clusters")]
	protected float m_fClustersPerHectare;

	[Attribute(defvalue: "3", uiwidget: UIWidgets.Slider, desc: "Typical radius of a cluster [m], each one 0.6 to 1.4 times this", params: "1.5 20 0.5", category: "Clusters")]
	protected float m_fClusterRadius;

	[Attribute(defvalue: "1.3", uiwidget: UIWidgets.Slider, desc: "Distance between trunks inside a cluster [m]", params: "0.8 8 0.1", category: "Clusters")]
	protected float m_fClusterSpacing;

	[Attribute(defvalue: "4.5", uiwidget: UIWidgets.Slider, desc: "Scattered trees keep at least this far from the trunks of a cluster, so that it stands out and has room to lean into [m]", params: "1 10 0.5", category: "Clusters")]
	protected float m_fClusterGap;

	[Attribute(defvalue: "3", uiwidget: UIWidgets.Slider, desc: "Tree lines inside the forest per hectare. 0 = none", params: "0 20 0.5", category: "Tree lines")]
	protected float m_fLinesPerHectare;

	[Attribute(defvalue: "30", uiwidget: UIWidgets.Slider, desc: "Typical length of a tree line [m], each one 0.6 to 1.4 times this", params: "8 150 1", category: "Tree lines")]
	protected float m_fLineLength;

	[Attribute(defvalue: "1.6", uiwidget: UIWidgets.Slider, desc: "Typical distance between trunks along a tree line [m]", params: "1 8 0.1", category: "Tree lines")]
	protected float m_fLineSpacing;

	[Attribute(defvalue: "0", desc: "The shape is a line, not an area: plant one tree line along it (field edge, ditch, road) and nothing else", category: "Tree lines")]
	protected bool m_bLineOnly;

	[Attribute(defvalue: "7", uiwidget: UIWidgets.Slider, desc: "How far the outer trunks of clusters, tree lines and clumps are tilted away from the others [deg], each one up to 1.4 times this", params: "0 20 0.5", category: "Clump rim")]
	protected float m_fOutwardTilt;

	[Attribute(defvalue: "0.15", uiwidget: UIWidgets.Slider, desc: "Share of the forest left open as clearings. 0 = none", params: "0 0.6 0.01", category: "Clearings")]
	protected float m_fClearingShare;

	[Attribute(defvalue: "25", uiwidget: UIWidgets.Slider, desc: "Size of the clearings [m]", params: "5 100 1", category: "Clearings")]
	protected float m_fClearingSize;

	[Attribute(defvalue: "2.1", uiwidget: UIWidgets.Slider, desc: "Neighbours this close [m] (average of the 5 nearest) or closer give the longest bare stems", params: "1 15 0.1", category: "Stem rule")]
	protected float m_fDenseDistance;

	[Attribute(defvalue: "5.7", uiwidget: UIWidgets.Slider, desc: "Neighbours this far apart [m] or farther give full crowns reaching low down", params: "2 30 0.1", category: "Stem rule")]
	protected float m_fOpenDistance;

	[Attribute(defvalue: "0.27", uiwidget: UIWidgets.Slider, desc: "Bare stem as a share of tree height where trees stand free (the models cover 0.2 to 0.69)", params: "0.2 0.69 0.01", category: "Stem rule")]
	protected float m_fStemOpen;

	[Attribute(defvalue: "0.62", uiwidget: UIWidgets.Slider, desc: "Bare stem as a share of tree height where trees stand close", params: "0.2 0.69 0.01", category: "Stem rule")]
	protected float m_fStemDense;

	[Attribute(defvalue: "160", uiwidget: UIWidgets.Slider, desc: "A tree is on the rim of a clump when its close neighbours leave this wide an angle free [deg]. Smaller = more trees count", params: "100 300 5", category: "Clump rim")]
	protected float m_fRimGap;

	[Attribute(defvalue: "0.9", uiwidget: UIWidgets.Slider, desc: "Share of the rim trees that get an outward sweeping model (8 to 14 m). The others only turn their curve outwards", params: "0 1 0.05", category: "Clump rim")]
	protected float m_fRimSweepShare;

	[Attribute(defvalue: "25", uiwidget: UIWidgets.Slider, desc: "Random turn of rim trees around the outward direction [deg, to either side]", params: "0 90 5", category: "Clump rim")]
	protected float m_fRimJitter;

	[Attribute(defvalue: "1", desc: "Tree tops must not grow into each other: sizes and leans are chosen so that they miss", category: "Tree tops")]
	protected bool m_bAvoidCrowns;

	[Attribute(defvalue: "0.25", uiwidget: UIWidgets.Slider, desc: "How far two tree tops may still reach into each other [m]. A trunk that cannot do better is left out", params: "0 1.5 0.05", category: "Tree tops")]
	protected float m_fCrownOverlap;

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

	[Attribute(defvalue: "2.5", uiwidget: UIWidgets.Slider, desc: "Random lean of the trunks [deg]", params: "0 8 0.1", category: "Trees")]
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
	protected static const int KIND_RIM = 4;         //!< sweeps outwards, only on the rim of a clump
	protected static const float NO_BEND = -1;
	protected static const float RIM_RADIUS = 1.1;   //!< neighbours within this many typical distances make a clump
	protected static const float SCATTERED = 1000;   //!< m_aOutward: not part of a cluster, OnRim decides
	protected static const float CLUSTER_MIDDLE = 2000; //!< m_aOutward: in the middle of a cluster, leans nowhere
	protected static const float MIDDLE_SHARE = 0.35;   //!< of a cluster's radius
	protected static const float EDGE_TILT = 0.6;       //!< of the outward tilt, for scattered trees on a clump rim
	protected static const float LINE_WIDTH = 0.45;     //!< trunks of a tree line stand up to this far off it [m]
	protected static const float LINE_PAIR_SHARE = 0.2; //!< steps along a tree line that get a second trunk beside
	protected static const float LINE_BREAK_SHARE = 0.05; //!< steps along a tree line followed by a gap
	protected static const float LINE_TURN = 1.2;       //!< how much a tree line may curve [deg per m]
	protected static const float LINE_STEP = 2;         //!< of the path a tree line is built from [m]
	protected static const int NEIGHBOURS = 5;       //!< crowding = average distance to this many nearest trunks
	protected static const int NOISE_CELLS = 32;
	protected static const int KEY_SPAN = 10000;     //!< grid key = x * KEY_SPAN + z
	protected static const int MAX_ATTEMPTS = 1000000;
	protected static const int FIT_TRIES = 24;           //!< sizes and leans tried until a tree top fits
	protected static const int CROWN_BANDS = 5;
	protected static const float CROWN_REACH = 12;       //!< trunks farther apart than this cannot touch [m]
	protected static const float TRUNK_CLEARANCE = 0.4;  //!< between the middles of two trunks [m]

	// the tree models, all six arrays in the same order
	protected static const ref array<string> TREE_NAMES = {
		"2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "12m", "15m",
		"6m_Bent", "7m_Bent", "8m_Bent", "9m_Bent",
		"9m_Stem35", "6m_Stem40", "7m_Stem45", "8m_Stem50",
		"12m_Stem55", "14m_Stem60", "16m_Stem65", "18m_Stem70",
		"Forked", "Pollard",
		"8m_Out40", "12m_Out50", "14m_Out55"
	};

	protected static const ref array<string> TREE_GUIDS = {
		"{68A5B4AC6839AB46}", "{87BC83D55091DB97}", "{2010CAE30294B0F0}", "{72348FDDF06D1CB8}", "{E0E9B5E5DE7C8291}",
		"{9ED307EC561D75F1}", "{AF1A5BBB0A8AFF07}", "{4AE46BE339FFB27A}", "{668A030ADF0AF900}", "{C22A31B8E78FD024}",
		"{B13A31380E72EE15}", "{C81926042EC53DA4}", "{A64242B305F4207D}", "{B826727CE36FCF22}",
		"{3E7F6BA16AE171A1}", "{3F073385D7BD65A5}", "{672501BCA5FA0D92}", "{886DB51B503808E8}",
		"{833C99EF1779C135}", "{519CFBB88027AD98}", "{FF9C8811811D63EF}", "{71AC52022F770C60}",
		"{35328705A2E1A620}", "{06326C2BFA2D9D05}",
		"{27C9FC55B067B27B}", "{90EA8BEF24CD8FDD}", "{8CC049B8B81F2433}"
	};

	//! height of the lowest crown over tree height, measured on the models
	protected static const ref array<float> TREE_STEMS = {
		0.27, 0.27, 0.29, 0.20, 0.28, 0.29, 0.30, 0.23, 0.29, 0.31,
		0.29, 0.28, 0.30, 0.23,
		0.35, 0.39, 0.44, 0.50,
		0.52, 0.58, 0.63, 0.69,
		0.27, 0.51,
		0.40, 0.48, 0.54
	};

	protected static const ref array<float> TREE_HEIGHTS = {
		2.1, 3.2, 4.2, 5.2, 6.7, 7.4, 8.2, 8.7, 12.0, 14.9,
		6.7, 7.5, 8.1, 8.7,
		8.8, 6.7, 7.4, 8.2,
		12.1, 14.0, 16.0, 17.9,
		8.1, 4.5,
		8.1, 11.8, 13.8
	};

	protected static const ref array<int> TREE_KINDS = {
		0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
		1, 1, 1, 1,
		0, 0, 0, 0,
		0, 0, 0, 0,
		2, 3,
		4, 4, 4
	};

	//! direction each trunk curves to, as in the model scripts (Docs/blender/poplars/p6_variants.py): degrees from the
	//! model's +X towards its +Z, -1 = no single direction
	protected static const ref array<float> TREE_BENDS = {
		355, 45, 270, 240, 355, 45, 270, 240, 45, 270,
		0, 100, 200, 290,
		240, 355, 45, 270,
		40, 150, 260, 320,
		-1, -1,
		0, 0, 0
	};

	protected static const ref array<string> BUSHES = {
		"{B48B7DD4E1C5FE40}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_0.et",
		"{AD7EFA7B1214DD21}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_0l.et",
		"{A35E15EBC6033C07}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_1.et",
		"{DA7492F3E6B63251}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_1l.et",
		"{CF0A210B7AC7B329}PrefabLibrary/DefaultLibrary/Vegetation/Bushes/b_corylus_avellana_2.et"
	};

	// leaves of every model, measured on its mesh, same order as TREE_NAMES: lowest and highest leaf height, then for
	// each of CROWN_BANDS slices from the bottom up the offset of its middle (x, z) and its radius [m]
	protected static const ref array<string> CROWN_SHAPES = {
		"0.58 1.93 -0.01 0.02 0.24 -0.01 0.04 0.29 0.02 0.01 0.27 0.02 0 0.27 0.06 -0.02 0.22",
		"0.89 2.96 0 -0.02 0.35 0.02 -0 0.39 0.04 0.06 0.34 0.06 0.08 0.3 0.09 0 0.27",
		"1.22 3.79 -0.04 -0.05 0.47 -0.04 -0.07 0.53 -0.07 -0.05 0.52 -0.04 -0.09 0.44 0.04 -0.1 0.41",
		"1.11 4.79 0.02 0.02 0.53 -0.02 -0.01 0.5 -0.03 -0.03 0.46 -0.05 -0.06 0.48 -0 -0.07 0.37",
		"2 6.36 -0.03 0.1 0.77 0 0.18 0.86 0.05 0.1 0.81 0.05 0.01 0.77 0.2 -0.03 0.65",
		"2.21 6.93 0.07 -0.03 0.82 0.07 -0.01 0.92 0.08 0.11 0.79 0.15 0.12 0.69 0.15 -0 0.49",
		"2.49 7.56 -0.1 -0.13 0.89 -0.06 -0.13 1.01 -0.06 -0.08 0.95 -0.06 -0.2 0.78 0.08 -0.24 0.67",
		"1.97 8.18 0.02 0.02 0.93 -0.02 -0.02 0.85 -0.05 -0.04 0.77 -0.06 -0.09 0.79 -0.05 -0.16 0.63",
		"3.57 11.45 0.08 -0.08 1.23 0.13 0.03 1.44 0.14 0.16 1.21 0.23 0.22 1.01 0.35 -0.05 0.78",
		"4.58 14.21 -0.22 -0.23 1.59 -0.07 -0.22 1.76 -0.11 -0.14 1.7 -0.07 -0.24 1.26 0.11 -0.45 1.19",
		"2.01 6.33 0.25 0.09 0.77 0.31 0.18 0.84 0.32 0.08 0.83 0.24 0.04 0.75 0.29 -0.01 0.66",
		"2.17 7.03 0.01 0.1 0.79 0.03 0.13 0.92 0.01 0.31 0.79 0.06 0.46 0.66 0.08 0.39 0.52",
		"2.49 7.69 -0.49 -0.23 0.87 -0.45 -0.26 1 -0.52 -0.22 0.91 -0.52 -0.26 0.75 -0.38 -0.34 0.7",
		"1.98 8.13 0.12 -0.21 0.91 0.09 -0.26 0.86 0.03 -0.29 0.8 -0 -0.26 0.79 0.06 -0.22 0.61",
		"3.04 8.34 0.04 -0.01 0.87 -0 -0.01 0.77 -0.09 -0.01 0.74 -0.07 -0.11 0.74 -0.02 -0.16 0.58",
		"2.74 6.44 -0.03 0.12 0.69 0 0.17 0.81 0.07 0.06 0.78 0.06 0.06 0.69 0.18 -0.02 0.61",
		"3.32 7.19 -0.02 0.01 0.7 0.09 0.08 0.8 0.07 0.11 0.73 0.15 0.17 0.59 0.16 0.02 0.47",
		"4.09 7.87 0.02 -0.25 0.7 -0.03 -0.2 0.85 -0.13 -0.15 0.87 -0.02 -0.21 0.63 0.11 -0.25 0.63",
		"5.91 11.42 0.3 0.19 1 0.29 0.27 0.98 0.19 0.16 0.86 0.07 0.1 0.84 0.04 -0.01 0.78",
		"7.87 13.67 -0.35 0.31 1.12 -0.36 0.47 1.35 -0.33 0.35 1.32 -0.44 0.33 1.15 -0.34 0.33 1.06",
		"9.95 15.37 -0.17 -0.75 1.23 -0.17 -0.74 1.37 -0.19 -0.72 1.38 -0.21 -0.77 1.06 -0.05 -0.86 0.95",
		"11.93 17.49 0.38 -0.21 1.52 0.4 -0.27 1.87 0.34 0.04 1.59 0.39 0.16 1.4 0.37 -0.17 0.97",
		"2.38 7.33 -0.05 -0.1 0.8 -0.02 -0.03 0.89 0.05 -0.03 0.85 0.04 -0.03 0.76 0.05 0 0.73",
		"2.33 4.25 0 -0.08 0.4 0.03 -0.08 0.66 0.04 -0.07 0.86 0.13 -0.03 1.08 0.17 -0.01 1.29",
		"3.24 7.8 0.4 -0.06 0.71 0.56 -0.12 0.82 0.6 -0.03 0.71 0.73 -0.15 0.6 0.93 -0.21 0.56",
		"5.6 11.35 0.56 0.08 0.96 0.69 0.01 0.95 0.79 -0.08 0.76 0.99 -0.05 0.77 1.17 -0.07 0.59",
		"7.32 13.37 0.65 0.18 1.06 0.87 0.32 1.25 1.08 0.16 1.22 1.24 0.05 1.14 1.56 -0.02 1"
	};

	// working data of one generation
	protected ref array<float> m_aX;
	protected ref array<float> m_aZ;
	protected ref array<float> m_aRoom;                 //!< distance this trunk wants to its neighbours
	protected ref map<int, ref array<int>> m_mCells;
	protected ref array<float> m_aNoise;
	protected float m_fCell;
	protected ref array<float> m_aPolygon;
	protected ref array<vector> m_aSpots;               //!< ground position of every trunk
	protected ref array<float> m_aOutward;              //!< direction out of its cluster or line [deg], SCATTERED or CLUSTER_MIDDLE
	protected ref array<float> m_aTilt;                 //!< share of the outward tilt this trunk gets
	protected ref array<ref GZ_PoplarCrown> m_aCrowns;  //!< per trunk, null until its tree stands
	protected ref array<ref array<float>> m_aShapes;    //!< CROWN_SHAPES as numbers
	protected float m_fMinX;
	protected float m_fMinZ;
	protected float m_fClearingLimit;                   //!< ClearingValue below this stays open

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
		return Math.Clamp((RawNoise(x, z, size) - 0.5) * 1.8 + 0.5, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	//! Smooth value noise as it comes, mostly in the middle of 0..1
	protected float RawNoise(float x, float z, float size)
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
		return Math.Lerp(low, high, tz);
	}

	//------------------------------------------------------------------------------------------------
	//! Low values become clearings; the finer second layer frays their edges
	protected float ClearingValue(float x, float z)
	{
		return RawNoise(x + 1031, z + 777, m_fClearingSize) + 0.35 * RawNoise(x + 263, z + 911, m_fClearingSize / 3);
	}

	//------------------------------------------------------------------------------------------------
	//! Find the value that leaves the wanted share of the forest open, by sampling the shape
	protected void SetClearings(float maxX, float maxZ)
	{
		m_fClearingLimit = -1;
		if (m_fClearingShare <= 0 || m_bLineOnly)
			return;

		array<float> samples = {};
		for (int sample = 0; sample < 20000 && samples.Count() < 3000; sample++)
		{
			float x = Math.Lerp(m_fMinX, maxX, m_RandomGenerator.RandFloat01());
			float z = Math.Lerp(m_fMinZ, maxZ, m_RandomGenerator.RandFloat01());
			if (Math2D.IsPointInPolygon(m_aPolygon, x, z))
				samples.Insert(ClearingValue(x - m_fMinX, z - m_fMinZ));
		}

		if (samples.IsEmpty())
			return;

		samples.Sort();
		int index = Math.Min(Math.Floor(samples.Count() * m_fClearingShare), samples.Count() - 1);
		m_fClearingLimit = samples[index];
	}

	//------------------------------------------------------------------------------------------------
	//! \return true if a trunk may go here: inside the shape and not in a clearing
	protected bool InForest(float x, float z)
	{
		if (m_bLineOnly)
			return true; // there is no area to stay inside

		return Math2D.IsPointInPolygon(m_aPolygon, x, z) && ClearingValue(x - m_fMinX, z - m_fMinZ) >= m_fClearingLimit;
	}

	//------------------------------------------------------------------------------------------------
	protected bool TryTrunk(BaseWorld world, float x, float z, float room, bool scattered)
	{
		vector spot;
		if (!InForest(x, z) || !HasRoom(x - m_fMinX, z - m_fMinZ, room, scattered) || !Ground(world, x, z, spot))
			return false;

		AddTrunk(x - m_fMinX, z - m_fMinZ, room);
		m_aSpots.Insert(spot);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Give the trunks of one cluster (from firstTrunk on) their direction away from its centre
	protected void AimOutwards(int firstTrunk, float radius)
	{
		float midX = 0;
		float midZ = 0;
		for (int i = firstTrunk; i < m_aX.Count(); i++)
		{
			midX += m_aX[i];
			midZ += m_aZ[i];
		}

		midX /= m_aX.Count() - firstTrunk;
		midZ /= m_aZ.Count() - firstTrunk;

		float middle = radius * MIDDLE_SHARE;
		for (int k = firstTrunk; k < m_aX.Count(); k++)
		{
			float dx = m_aX[k] - midX;
			float dz = m_aZ[k] - midZ;
			float away = Math.Sqrt(dx * dx + dz * dz);
			if (away < middle)
			{
				m_aOutward[k] = CLUSTER_MIDDLE;
				continue;
			}

			m_aOutward[k] = Math.Atan2(dx, dz) * Math.RAD2DEG; // as OnRim: 0 = +Z, 90 = +X
			// the farther out, the more it is tilted: the cluster fans open
			m_aTilt[k] = 0.5 + 0.5 * Math.Clamp((away - middle) / Math.Max(radius - middle, 0.1), 0, 1);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Round groups of close-standing trunks; \return how many clusters got at least one
	protected int PlantClusters(BaseWorld world, float maxX, float maxZ)
	{
		int wanted = Math.Round(SCR_Math2D.GetPolygonArea(m_aPolygon) / 10000 * m_fClustersPerHectare);
		if (m_fClustersPerHectare > 0)
			wanted = Math.Max(wanted, 1); // a small forest still gets one

		int clusters = 0;
		for (int attempt = 0; attempt < wanted * 10 && clusters < wanted && m_aSpots.Count() < m_iMaxTrees; attempt++)
		{
			float centreX = Math.Lerp(m_fMinX, maxX, m_RandomGenerator.RandFloat01());
			float centreZ = Math.Lerp(m_fMinZ, maxZ, m_RandomGenerator.RandFloat01());
			if (!InForest(centreX, centreZ))
				continue;

			float radius = m_fClusterRadius * (0.6 + 0.8 * m_RandomGenerator.RandFloat01());
			int size = Math.Max(3, Math.Round(0.6 * Math.PI * radius * radius / (m_fClusterSpacing * m_fClusterSpacing)));
			int planted = 0;
			int firstTrunk = m_aX.Count();
			for (int dart = 0; dart < size * 8 && planted < size && m_aSpots.Count() < m_iMaxTrees; dart++)
			{
				float turn = m_RandomGenerator.RandFloat01() * Math.PI * 2;
				float away = radius * Math.Sqrt(m_RandomGenerator.RandFloat01());
				float room = m_fClusterSpacing * (0.8 + 0.4 * m_RandomGenerator.RandFloat01());
				if (TryTrunk(world, centreX + Math.Cos(turn) * away, centreZ + Math.Sin(turn) * away, room, false))
					planted++;
			}

			if (planted > 0)
			{
				clusters++;
				AimOutwards(firstTrunk, radius);
			}
		}

		return clusters;
	}

	//------------------------------------------------------------------------------------------------
	//! One trunk of a tree line, \param offset to the right of the line (negative = left); it leans to that side
	protected bool PlantInRow(BaseWorld world, float x, float z, float heading, float offset, float tilt)
	{
		if (m_aSpots.Count() >= m_iMaxTrees)
			return false;

		float right = (heading + 90) * Math.DEG2RAD;
		if (!TryTrunk(world, x + Math.Sin(right) * offset, z + Math.Cos(right) * offset, m_fLineSpacing * 0.7, false))
			return false;

		float side = heading + 90;
		if (offset < 0)
			side = heading - 90;

		int last = m_aX.Count() - 1;
		m_aOutward[last] = Math.Repeat(side + (m_RandomGenerator.RandFloat01() - 0.5) * 60, 360);
		m_aTilt[last] = tilt;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Trunks strung along a path, a little off it to either side, with pairs and gaps; \return how many were planted
	protected int PlantRow(BaseWorld world, notnull array<vector> path)
	{
		array<float> reach = { 0 };
		float length = 0;
		for (int i = 1; i < path.Count(); i++)
		{
			length += vector.DistanceXZ(path[i - 1], path[i]);
			reach.Insert(length);
		}

		int first = m_aX.Count();
		float firstHeading = 0;
		float lastHeading = 0;
		float at = 0;
		int segment = 1;
		while (at <= length && m_aSpots.Count() < m_iMaxTrees)
		{
			while (segment < path.Count() - 1 && reach[segment] < at)
			{
				segment++;
			}

			vector from = path[segment - 1];
			vector to = path[segment];
			float part = Math.Max(reach[segment] - reach[segment - 1], 0.001);
			float share = Math.Clamp((at - reach[segment - 1]) / part, 0, 1);
			float x = Math.Lerp(from[0], to[0], share);
			float z = Math.Lerp(from[2], to[2], share);
			float heading = Math.Atan2(to[0] - from[0], to[2] - from[2]) * Math.RAD2DEG;

			float offset = (m_RandomGenerator.RandFloat01() * 2 - 1) * LINE_WIDTH;
			if (PlantInRow(world, x, z, heading, offset, 0.3 + 0.5 * m_RandomGenerator.RandFloat01()))
			{
				if (m_aX.Count() == first + 1)
					firstHeading = heading;

				lastHeading = heading;
			}

			// now and then a second trunk on the other side, the two leaning apart
			if (m_RandomGenerator.RandFloat01() < LINE_PAIR_SHARE)
			{
				float beside = 1.2 + 0.4 * m_RandomGenerator.RandFloat01();
				if (offset > 0)
					beside = -beside;

				PlantInRow(world, x, z, heading, beside, 1);
			}

			at += m_fLineSpacing * (0.75 + 0.6 * m_RandomGenerator.RandFloat01());
			if (m_RandomGenerator.RandFloat01() < LINE_BREAK_SHARE)
				at += m_fLineSpacing * (1.5 + 2 * m_RandomGenerator.RandFloat01());
		}

		int planted = m_aX.Count() - first;
		if (planted > 2) // the two ends lean along the line, away from it
		{
			m_aOutward[first] = Math.Repeat(firstHeading + 180, 360);
			m_aTilt[first] = 0.9;
			m_aOutward[first + planted - 1] = Math.Repeat(lastHeading, 360);
			m_aTilt[first + planted - 1] = 0.9;
		}

		return planted;
	}

	//------------------------------------------------------------------------------------------------
	//! Gently winding tree lines at random places; \return how many got at least one trunk
	protected int PlantLines(BaseWorld world, float maxX, float maxZ)
	{
		float hectares = SCR_Math2D.GetPolygonArea(m_aPolygon) / 10000;
		int wanted = Math.Round(hectares * m_fLinesPerHectare);
		if (m_fLinesPerHectare > 0 && hectares > 0.1)
			wanted = Math.Max(wanted, 1);

		int lines = 0;
		for (int attempt = 0; attempt < wanted * 10 && lines < wanted && m_aSpots.Count() < m_iMaxTrees; attempt++)
		{
			float x = Math.Lerp(m_fMinX, maxX, m_RandomGenerator.RandFloat01());
			float z = Math.Lerp(m_fMinZ, maxZ, m_RandomGenerator.RandFloat01());
			if (!InForest(x, z))
				continue;

			float length = m_fLineLength * (0.6 + 0.8 * m_RandomGenerator.RandFloat01());
			float heading = m_RandomGenerator.RandFloat01() * 360;
			float turn = (m_RandomGenerator.RandFloat01() * 2 - 1) * LINE_TURN;
			// start half a length back, so that the picked spot is the middle of the line
			x -= Math.Sin(heading * Math.DEG2RAD) * length * 0.5;
			z -= Math.Cos(heading * Math.DEG2RAD) * length * 0.5;
			heading -= turn * length * 0.5;

			array<vector> path = new array<vector>();
			for (float done = 0; done <= length; done += LINE_STEP)
			{
				path.Insert(Vector(x, 0, z));
				x += Math.Sin(heading * Math.DEG2RAD) * LINE_STEP;
				z += Math.Cos(heading * Math.DEG2RAD) * LINE_STEP;
				heading += turn * LINE_STEP + (m_RandomGenerator.RandFloat01() - 0.5) * 8;
			}

			if (path.Count() > 1 && PlantRow(world, path) > 0)
				lines++;
		}

		return lines;
	}

	//------------------------------------------------------------------------------------------------
	//! \return true if no placed trunk is too close to the spot
	protected bool HasRoom(float x, float z, float room, bool scattered)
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
					if (scattered && m_aOutward[other] != SCATTERED)
						wanted = Math.Max(wanted, m_fClusterGap);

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
		m_aOutward.Insert(SCATTERED);
		m_aTilt.Insert(0);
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

		if (kind == KIND_RIM)
			return 0; // picked by PickRimTree only

		return 1;
	}

	//------------------------------------------------------------------------------------------------
	//! A trunk with close neighbours on one side only. \param[out] yaw direction away from them [deg, 0 = +Z, 90 = +X]
	protected bool OnRim(int index, out float yaw)
	{
		float radius = m_fSpacing * RIM_RADIUS;
		int cx = Math.Floor(m_aX[index] / m_fCell);
		int cz = Math.Floor(m_aZ[index] / m_fCell);
		int reach = Math.Ceil(radius / m_fCell);
		array<float> bearings = {};
		array<int> cell;
		for (int a = cx - reach; a <= cx + reach; a++)
		{
			for (int b = cz - reach; b <= cz + reach; b++)
			{
				if (!m_mCells.Find(a * KEY_SPAN + b, cell))
					continue;

				foreach (int other : cell)
				{
					float dx = m_aX[other] - m_aX[index];
					float dz = m_aZ[other] - m_aZ[index];
					if (other != index && dx * dx + dz * dz < radius * radius)
						bearings.Insert(Math.Atan2(dx, dz) * Math.RAD2DEG);
				}
			}
		}

		if (bearings.Count() < 2)
			return false; // not in a clump

		bearings.Sort();
		float widest = 0;
		foreach (int i, float bearing : bearings)
		{
			float gap;
			if (i + 1 < bearings.Count())
				gap = bearings[i + 1] - bearing;
			else
				gap = bearings[0] + 360 - bearing;

			if (gap > widest)
			{
				widest = gap;
				yaw = bearing + gap * 0.5;
			}
		}

		return widest >= m_fRimGap;
	}

	//------------------------------------------------------------------------------------------------
	//! One of the outward sweeping models, by height; -1 where they would be far too tall
	protected int PickRimTree(float height)
	{
		array<int> models = {};
		array<float> weights = {};
		float total = 0;
		foreach (int i, int kind : TREE_KINDS)
		{
			if (kind != KIND_RIM || TREE_HEIGHTS[i] > m_fMaxHeight + 0.5 || TREE_HEIGHTS[i] > height * 1.6)
				continue;

			float heightFit = (TREE_HEIGHTS[i] - height) / (0.3 * height);
			float weight = 0.05 + Math.Pow(2.718281828, -heightFit * heightFit);
			models.Insert(i);
			weights.Insert(weight);
			total += weight;
		}

		if (models.IsEmpty())
			return -1;

		float pick = m_RandomGenerator.RandFloat01() * total;
		foreach (int j, float value : weights)
		{
			pick -= value;
			if (pick <= 0)
				return models[j];
		}

		return models[models.Count() - 1];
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
	//! The detector is shared with the game's own generators: they get theirs back
	protected override void ClearObstacles()
	{
		super.ClearObstacles();
		s_ObstacleDetector = new SCR_ObstacleDetector();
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
	protected IEntitySource Spawn(WorldEditorAPI api, IEntitySource source, ResourceName prefab, vector position, float pitch, float yaw, float roll)
	{
		IEntitySource entity = api.CreateEntity(prefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(position), vector.Zero);
		if (entity)
			api.SetVariableValue(entity, null, "angles", string.Format("%1 %2 %3", pitch, yaw, roll));

		return entity;
	}

	//------------------------------------------------------------------------------------------------
	//! Entity angles (pitch, yaw, roll order of MatrixToAngles) for a trunk turned to yaw whose top leans towards
	//! (leanX, leanZ), given as metres sideways per metre of height
	protected vector LeaningAngles(float yaw, float leanX, float leanZ)
	{
		vector up = Vector(leanX, 1, leanZ);
		up.Normalize();
		vector ahead = Vector(Math.Sin(yaw * Math.DEG2RAD), 0, Math.Cos(yaw * Math.DEG2RAD));
		vector mat[3];
		mat[1] = up;
		mat[0] = (up * ahead).Normalized();
		mat[2] = (mat[0] * up).Normalized();
		return Math3D.MatrixToAngles(mat); // yaw, pitch, roll
	}

	//------------------------------------------------------------------------------------------------
	protected void ReadCrownShapes()
	{
		m_aShapes = new array<ref array<float>>();
		foreach (string line : CROWN_SHAPES)
		{
			array<string> words = new array<string>();
			line.Split(" ", words, true);
			array<float> values = new array<float>();
			foreach (string word : words)
			{
				values.Insert(word.ToFloat());
			}

			m_aShapes.Insert(values);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The tree top a model would have, turned to yaw and leaning by (leanX, leanZ)
	protected GZ_PoplarCrown MakeCrown(int model, vector foot, float yaw, float leanX, float leanZ)
	{
		array<float> shape = m_aShapes[model];
		GZ_PoplarCrown crown = new GZ_PoplarCrown();
		crown.m_vFoot = foot;
		crown.m_fLeanX = leanX;
		crown.m_fLeanZ = leanZ;
		crown.m_fFrom = foot[1] + shape[0];
		crown.m_fTo = foot[1] + shape[1];

		float turnCos = Math.Cos(yaw * Math.DEG2RAD);
		float turnSin = Math.Sin(yaw * Math.DEG2RAD);
		for (int band = 0; band < CROWN_BANDS; band++)
		{
			float offsetX = shape[2 + band * 3];
			float offsetZ = shape[3 + band * 3];
			float radius = shape[4 + band * 3];
			float height = shape[0] + (shape[1] - shape[0]) * (band + 0.5) / CROWN_BANDS;
			float x = offsetX * turnCos + offsetZ * turnSin + leanX * height;
			float z = offsetZ * turnCos - offsetX * turnSin + leanZ * height;
			crown.m_fReach = Math.Max(crown.m_fReach, Math.Sqrt(x * x + z * z) + radius);
			crown.m_aDiscs.Insert(Vector(foot[0] + x, radius, foot[2] + z));
		}

		return crown;
	}

	//------------------------------------------------------------------------------------------------
	//! How far the discs of one top reach into another top, at the heights of the first one's discs [m]
	protected float DiscsInto(GZ_PoplarCrown a, GZ_PoplarCrown b)
	{
		float deepest = 0;
		for (int band = 0; band < CROWN_BANDS; band++)
		{
			float height = a.m_fFrom + (a.m_fTo - a.m_fFrom) * (band + 0.5) / CROWN_BANDS;
			if (height < b.m_fFrom || height > b.m_fTo)
				continue; // above or below the other top

			float at = Math.Clamp((height - b.m_fFrom) / (b.m_fTo - b.m_fFrom) * CROWN_BANDS - 0.5, 0, CROWN_BANDS - 1);
			int low = Math.Min(Math.Floor(at), CROWN_BANDS - 2);
			float share = at - low;
			vector lower = b.m_aDiscs[low];
			vector upper = b.m_aDiscs[low + 1];
			vector disc = a.m_aDiscs[band];
			float dx = disc[0] - Math.Lerp(lower[0], upper[0], share);
			float dz = disc[2] - Math.Lerp(lower[2], upper[2], share);
			float touching = disc[1] + Math.Lerp(lower[1], upper[1], share);
			deepest = Math.Max(deepest, touching - Math.Sqrt(dx * dx + dz * dz));
		}

		return deepest;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[out] pushX, pushZ points away from the trees that are in the way
	//! \return how far this top (or trunk) is inside its worst neighbour [m], 0 = free
	protected float Overlap(GZ_PoplarCrown crown, notnull array<GZ_PoplarCrown> others, out float pushX, out float pushZ)
	{
		pushX = 0;
		pushZ = 0;
		float worst = 0;
		foreach (GZ_PoplarCrown other : others)
		{
			float awayX = crown.m_vFoot[0] - other.m_vFoot[0];
			float awayZ = crown.m_vFoot[2] - other.m_vFoot[2];
			float apart = Math.Sqrt(awayX * awayX + awayZ * awayZ);
			if (apart > crown.m_fReach + other.m_fReach)
				continue;

			float deep = Math.Max(DiscsInto(crown, other), DiscsInto(other, crown));
			for (float height = 1; height <= 5; height += 2) // trunks must not run into each other
			{
				float dx = awayX + (crown.m_fLeanX - other.m_fLeanX) * height;
				float dz = awayZ + (crown.m_fLeanZ - other.m_fLeanZ) * height;
				deep = Math.Max(deep, TRUNK_CLEARANCE - Math.Sqrt(dx * dx + dz * dz));
			}

			if (deep > 0 && apart > 0.01)
			{
				pushX += awayX / apart * deep;
				pushZ += awayZ / apart * deep;
			}

			worst = Math.Max(worst, deep);
		}

		return worst;
	}

	//------------------------------------------------------------------------------------------------
	//! Tops of the trees already standing around a trunk
	protected void NearCrowns(int index, notnull array<GZ_PoplarCrown> found)
	{
		found.Clear();
		int cx = Math.Floor(m_aX[index] / m_fCell);
		int cz = Math.Floor(m_aZ[index] / m_fCell);
		int reach = Math.Ceil(CROWN_REACH / m_fCell);
		array<int> cell;
		for (int a = cx - reach; a <= cx + reach; a++)
		{
			for (int b = cz - reach; b <= cz + reach; b++)
			{
				if (!m_mCells.Find(a * KEY_SPAN + b, cell))
					continue;

				foreach (int other : cell)
				{
					if (other != index && m_aCrowns[other])
						found.Insert(m_aCrowns[other]);
				}
			}
		}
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
		if (!shape || shape.Count() < 2 || (!m_bLineOnly && shape.Count() < 3))
		{
			Print("GZ_PoplarForest: the shape needs at least three points (two for a tree line)", LogLevel.WARNING);
			return;
		}

		BaseWorld world = api.GetWorld();
		if (!world)
			return;

		if (newSeed)
			SetSeed();

		m_RandomGenerator.SetSeed(m_iSeed);

		array<float> polygon = {};
		m_aPolygon = polygon;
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
		// the largest distance two trunks can want between them
		m_fCell = Math.Max(m_fSpacing * 2, Math.Max(m_fClusterSpacing * 1.2, m_fClusterGap));
		m_aSpots = {};
		m_aOutward = {};
		m_aTilt = {};
		if (m_bLineOnly)
		{
			minX -= 10; // trunks stand a little off the line; the grid and the noise want positive coordinates
			minZ -= 10;
		}

		m_fMinX = minX;
		m_fMinZ = minZ;
		SetClearings(maxX, maxZ);

		// the old trees go first, or 'avoid objects' would keep the new ones away from their trunks
		IEntitySource source = api.EntityToSource(this);
		api.BeginEditSequence(source);
		DeleteAllChildren();

		// 1. scatter the trunks
		// look for obstacles over the whole shape, the generator's own bounds need not cover it
		GZ_WaterObstacleDetector detector = new GZ_WaterObstacleDetector();
		detector.SetAvoidWater(m_bAvoidWater);
		detector.ReadWater(api.GetWorld(), Vector(minX - 20, -1000, minZ - 20), Vector(maxX + 20, 1000, maxZ + 20));
		s_ObstacleDetector = detector;
		SetAvoidOptions();
		s_ObstacleDetector.RefreshObstaclesByAABB(Vector(minX, -1000, minZ), Vector(maxX, 1000, maxZ));

		int lines = 0;
		int lined = 0;
		int clusters = 0;
		int clustered = 0;
		int attempts = 0;
		if (m_bLineOnly)
		{
			lined = PlantRow(world, shape);
			lines = 1;
		}
		else
		{
			lines = PlantLines(world, maxX, maxZ);
			lined = m_aSpots.Count();
			clusters = PlantClusters(world, maxX, maxZ);
			clustered = m_aSpots.Count() - lined;
			attempts = Math.Min((maxX - minX) * (maxZ - minZ) / (m_fSpacing * m_fSpacing) * 30, MAX_ATTEMPTS);
		}

		vector spot;
		for (int attempt = 0; attempt < attempts && m_aSpots.Count() < m_iMaxTrees; attempt++)
		{
			float x = Math.Lerp(minX, maxX, m_RandomGenerator.RandFloat01());
			float z = Math.Lerp(minZ, maxZ, m_RandomGenerator.RandFloat01());
			float patch = Noise(x - minX, z - minZ, m_fPatchSize);
			float room = m_fSpacing * Math.Pow(2, m_fVariation * (2 * patch - 1));
			TryTrunk(world, x, z, room, true);
		}

		// 2. and 3. crowding decides the model
		ReadCrownShapes();
		m_aCrowns = new array<ref GZ_PoplarCrown>();
		m_aCrowns.Resize(m_aSpots.Count());
		array<GZ_PoplarCrown> nearby = new array<GZ_PoplarCrown>();
		array<float> crowding = {};
		array<int> bandCount = { 0, 0, 0 };
		array<float> bandStem = { 0, 0, 0 };
		int trees = 0;
		int rimTrees = 0;
		int sweeping = 0;
		int refitted = 0;
		int crowdedOut = 0;
		foreach (int i, vector position : m_aSpots)
		{
			float crowd = Crowding(i);
			crowding.Insert(crowd);

			float stem = Math.Lerp(m_fStemOpen, m_fStemDense, crowd) + (m_RandomGenerator.RandFloat01() - 0.5) * 0.06;
			// neighbouring trees are of similar size: the height comes from its own, wider noise
			float preferred = Math.Lerp(m_fMinHeight, m_fMaxHeight, Noise(m_aX[i] + 517, m_aZ[i] + 131, m_fPatchSize * 1.7));
			float outward = m_aOutward[i];
			bool rim = outward != SCATTERED && outward != CLUSTER_MIDDLE; // outer cluster trunks and tree lines
			float tilt = m_aTilt[i];
			if (outward == SCATTERED)
			{
				rim = OnRim(i, outward);
				if (rim)
					tilt = EDGE_TILT;
			}

			// where the tilt is small, as for much of a tree line, fewer sweeping models: only three exist
			float sweepShare = m_fRimSweepShare;
			if (tilt < 0.7)
				sweepShare *= 0.5;

			if (m_bAvoidCrowns)
				NearCrowns(i, nearby);

			// try sizes and leans until the top misses its neighbours; keep the best one
			ref GZ_PoplarCrown best = null;
			float bestDeep = 0;
			int model = -1;
			float yaw = 0;
			float leanX = 0;
			float leanZ = 0;
			float sink = 0;
			float pushX = 0;
			float pushZ = 0;
			int fit = 0;
			for (fit = 0; fit < FIT_TRIES; fit++)
			{
				float height = preferred;
				float share = stem;
				if (fit >= 3) // another size or stem length gets its top out of the way
				{
					height = preferred * (0.5 + 0.9 * m_RandomGenerator.RandFloat01());
					share = stem + (m_RandomGenerator.RandFloat01() - 0.5) * 0.35;
				}

				int tried = -1;
				if (rim && m_RandomGenerator.RandFloat01() < sweepShare)
					tried = PickRimTree(height);

				if (tried < 0)
					tried = PickTree(share, height);

				if (tried < 0)
					break;

				float tryX = Math.Tan((m_RandomGenerator.RandFloat01() - 0.5) * 2 * m_fLean * Math.DEG2RAD);
				float tryZ = Math.Tan((m_RandomGenerator.RandFloat01() - 0.5) * 2 * m_fLean * Math.DEG2RAD);
				float tryYaw = m_RandomGenerator.RandFloat01() * 360;
				float trySink = 0;
				if (rim)
				{
					// the random lean must never work against the outward one
					float outX = Math.Sin(outward * Math.DEG2RAD);
					float outZ = Math.Cos(outward * Math.DEG2RAD);
					float along = tryX * outX + tryZ * outZ;
					if (along < 0)
					{
						tryX -= 2 * along * outX;
						tryZ -= 2 * along * outZ;
					}

					// later tries may lean harder and a little to the side, still outwards
					float late = Math.Max(fit - 6, 0) / (FIT_TRIES - 7.0);
					float angle = m_fOutwardTilt * tilt * (0.6 + 0.8 * m_RandomGenerator.RandFloat01()) * (1 + 0.6 * late) * Math.DEG2RAD;
					float bearing = outward + (m_RandomGenerator.RandFloat01() - 0.5) * 60 * late;
					tryX += Math.Sin(bearing * Math.DEG2RAD) * Math.Tan(angle);
					tryZ += Math.Cos(bearing * Math.DEG2RAD) * Math.Tan(angle);
					trySink = Math.Sin(angle) * 0.3; // or one side of the foot would lift
					if (TREE_BENDS[tried] != NO_BEND)
					{
						// the model's curve points to yaw 90 - bend before it is turned
						float jitter = (m_RandomGenerator.RandFloat01() - 0.5) * 2 * m_fRimJitter;
						tryYaw = Math.Repeat(bearing - (90 - TREE_BENDS[tried]) + jitter, 360);
					}
				}
				else if (fit >= 3 && (pushX != 0 || pushZ != 0))
				{
					// a free tree grows away from the ones in its way
					float dodge = m_fOutwardTilt * (0.5 + m_RandomGenerator.RandFloat01()) * Math.DEG2RAD;
					float length = Math.Sqrt(pushX * pushX + pushZ * pushZ);
					tryX += pushX / length * Math.Tan(dodge);
					tryZ += pushZ / length * Math.Tan(dodge);
					trySink = Math.Sin(dodge) * 0.3;
					if (TREE_BENDS[tried] != NO_BEND)
						tryYaw = Math.Repeat(Math.Atan2(pushX, pushZ) * Math.RAD2DEG - (90 - TREE_BENDS[tried]), 360);
				}

				GZ_PoplarCrown crown = MakeCrown(tried, position, tryYaw, tryX, tryZ);
				float deep = 0;
				if (m_bAvoidCrowns)
					deep = Overlap(crown, nearby, pushX, pushZ);

				if (!best || deep < bestDeep)
				{
					best = crown;
					bestDeep = deep;
					model = tried;
					yaw = tryYaw;
					leanX = tryX;
					leanZ = tryZ;
					sink = trySink;
				}

				if (deep <= 0)
					break;
			}

			if (!best)
				continue;

			if (m_bAvoidCrowns && bestDeep > m_fCrownOverlap)
			{
				crowdedOut++;
				continue;
			}

			vector planted = position;
			planted[1] = planted[1] - m_fSink - sink;
			ResourceName prefab = TREE_GUIDS[model] + TREE_DIR + TREE_NAMES[model] + ".et";
			vector angles = LeaningAngles(yaw, leanX, leanZ);
			if (!Spawn(api, source, prefab, planted, angles[1], angles[0], angles[2]))
				continue;

			m_aCrowns[i] = best;
			if (fit > 0)
				refitted++;

			if (rim)
				rimTrees++;

			if (TREE_KINDS[model] == KIND_RIM)
				sweeping++;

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
				if (!InForest(bx, bz) || !Ground(world, bx, bz, spot))
					continue;

				int variant = m_RandomGenerator.RandInt(0, BUSHES.Count());
				if (Spawn(api, source, BUSHES[variant], spot, 0, m_RandomGenerator.RandFloat01() * 360, 0))
					bushes++;
			}
		}

		api.EndEditSequence(source);
		ClearObstacles();

		if (m_bPrintStats)
		{
			float hectares = 0;
			if (!m_bLineOnly)
				hectares = SCR_Math2D.GetPolygonArea(polygon) / 10000;

			PrintFormat("GZ_PoplarForest: %1 trees and %2 bushes on %3 ha", trees, bushes, hectares, level: LogLevel.NORMAL);
			PrintFormat("GZ_PoplarForest:   tree tops: %1 trees took another size or lean to miss their neighbours, %2 trunks left out", refitted, crowdedOut, level: LogLevel.NORMAL);
			PrintFormat("GZ_PoplarForest:   %1 tree lines with %2 trunks", lines, lined, level: LogLevel.NORMAL);
			PrintFormat("GZ_PoplarForest:   %1 clusters with %2 trunks, %3 of the area left as clearings", clusters, clustered, m_fClearingShare, level: LogLevel.NORMAL);
			PrintFormat("GZ_PoplarForest:   %1 trees on clump rims, %2 of them sweeping outwards", rimTrees, sweeping, level: LogLevel.NORMAL);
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
		m_aSpots = null;
		m_aOutward = null;
		m_aTilt = null;
		m_aCrowns = null;
		m_aShapes = null;
		m_aPolygon = null;
	}

#endif // WORKBENCH
}
