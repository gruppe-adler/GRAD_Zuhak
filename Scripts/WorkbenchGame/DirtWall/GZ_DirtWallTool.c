#ifdef WORKBENCH
//! Placing tool for the mud wall set (Prefabs/Structures/DirtWall_01): walls, columns and gates one after the other,
//! the way the canal tool lays canal pieces.
//!
//! A see-through ghost of the chosen piece follows the cursor. Left click or Space places it. After the first piece the
//! tool "chains": the ghost sits at the end of the last piece, runs on straight, and turns toward the cursor when the
//! cursor is off to the side (snapped to a few degrees). Each piece runs into the one before it by the generator's joint
//! overlap, so the joints hide the way they do in the wall generator (a piece runs into the next by the joint of the
//! piece, the half column "XXS" only by 0.1 m: it is a stub, the generator treats it so too).
//!
//! Wall run (drag and drop, like the tunnel tool's path): every free end of a placed wall piece shows a small orange ball.
//! Press on one, drag, and let go on another free end (or on the ground): the tool fills the way between with wall pieces,
//! straight, the pieces of the chosen kind first and shorter ones where the length needs them, left and right halves
//! paired the way the damage states expect. Nothing that stands is moved: what the pieces miss by is spread over the joints
//! (each joint runs in or out by at most the "fit slack"). Space while dragging: another mix. After letting go, Space
//! replaces the run by another mix; Backspace removes the run (it stays selected).
//!
//! Keys (none of them is a Workbench shortcut): Up / Down = kind (long wall, short wall, round wall, column, gate),
//! Left / Right = piece of the kind (walls pick the next piece at random by themselves), Page Up / Page Down = turn the first piece,
//! Space or Return = place, Backspace = take the last piece back (else the selected wall pieces), Escape = end the chain
//! (or cancel a drag), N / B = go on from the end / the start of the selected wall piece. A click on a free end goes on
//! from that end.
//!
//! The piece lengths in the catalogue below are the "body_m" of Docs/blender/dirt_walls (export.json): update them
//! when a piece is rebuilt with another length.

//! One piece the tool can place
class GZ_DirtWallPiece
{
	string m_sName;
	string m_sFile;			// file name of the prefab, to recognise placed pieces
	ResourceName m_Prefab;
	float m_fBody;			// length along the wall from the origin to the far end, metres
	int m_iGroup;
	int m_iSide;			// 1: left half (joint at its far end), 2: right half (joint at its start), 0: none
	bool m_bGate;
	bool m_bStub;			// the half column: it runs into its neighbours only by a short joint

	static GZ_DirtWallPiece Make(string name, string prefab, float body, int group, int side = 0, bool gate = false)
	{
		GZ_DirtWallPiece piece = new GZ_DirtWallPiece();
		piece.m_sName = name;
		piece.m_sFile = "DirtWall_01_" + name + ".et";
		piece.m_Prefab = prefab;
		piece.m_fBody = body;
		piece.m_iGroup = group;
		piece.m_iSide = side;
		piece.m_bGate = gate;
		return piece;
	}
}

//! A piece the tool has placed in the running chain
class GZ_DirtWallLink
{
	IEntitySource m_Src;
	vector m_vEnd;			// where the chain goes on from (the far end of the piece)
	float m_fHeading;		// degrees, 0 = +Z
	bool m_bGate;
	int m_iSide;
	int m_iGroup;
	int m_iPiece;			// index in the catalogue
	bool m_bJointEnd;		// the end the chain goes on from is the damaged end of a half
}

//! One end of a placed wall piece: where a run can start or stop
class GZ_WallNode
{
	IEntitySource m_Src;
	int m_iPiece;			// index in the catalogue
	bool m_bFar;			// the far end of the piece (else its start)
	vector m_vPos;
	float m_fHeading;		// degrees: the way a new piece runs on from this end
	bool m_bJoint;			// the damaged end of a half (far end of a left half, start of a right half)
}

//! One piece of a planned run
class GZ_WallStep
{
	int m_iPiece;
	vector m_vOrigin;
	float m_fHeading;
}

//! A planned run between two points, or why there is none
class GZ_WallRun
{
	ref array<ref GZ_WallStep> m_aSteps = {};
	string m_sFail;
	vector m_vFrom;
	vector m_vTo;
	float m_fHeading;
	float m_fLength;		// wall length, first origin to last far end, metres
	float m_fAdjust;		// how far every joint was pushed in (+) or out (-) to make the pieces fit, metres
	float m_fMissed;		// a run to the ground: how far the far end lies beyond (+) or short of (-) the point
}

class GZ_DirtWallTool : GZ_KitBase
{
	[Attribute("0.5", UIWidgets.EditBox, "How far a piece runs into the one before it, metres (the generator's joint overlap)", category: "Dirt wall")]
	protected float m_fOverlap;

	[Attribute("0.5", UIWidgets.EditBox, "How far a wall runs into a gate (and a gate into a wall), metres: the gates end in the same rounded nose as the wall halves, so the joint overlap fits", category: "Dirt wall")]
	protected float m_fGateOverlap;

	[Attribute("5", UIWidgets.EditBox, "Turning toward the cursor snaps to steps of this many degrees, 0 = free", category: "Dirt wall")]
	protected float m_fAngleStep;

	[Attribute("7", UIWidgets.EditBox, "Within this many degrees of straight on the chain runs straight", category: "Dirt wall")]
	protected float m_fStraightSnap;

	[Attribute("1.5", UIWidgets.EditBox, "The chain only turns when the cursor is this far from the end of the last piece, metres", category: "Dirt wall")]
	protected float m_fAimDistance;

	[Attribute("0", UIWidgets.EditBox, "Pieces sit this much deeper than the lowest ground under them, metres", category: "Dirt wall")]
	protected float m_fSink;

	[Attribute("1.2", UIWidgets.EditBox, "How close, in metres, the cursor ray has to pass to a free wall end to pick it", category: "Dirt wall")]
	protected float m_fPickRadius;

	[Attribute("0.15", UIWidgets.EditBox, "Wall run: the most every joint may run further in or out than the joint overlap to make the pieces fit, metres. Larger fits more lengths with the pieces you chose, smaller keeps the joints as the generator makes them", category: "Dirt wall")]
	protected float m_fFitSlack;

	[Attribute("1", UIWidgets.CheckBox, "Mark the free wall ends near the cursor with orange balls (the ends a run can start from or stop at)", category: "Dirt wall")]
	protected bool m_bNodeMarkers;

	protected static const int GROUP_LONG = 0;
	protected static const int GROUP_SHORT = 1;
	protected static const int GROUP_ROUND = 2;
	protected static const int GROUP_COLUMN = 3;
	protected static const int GROUP_GATE = 4;
	protected static const int GROUP_COUNT = 5;
	protected static const float TURN_STEP = 15;
	protected static const float TURN_LIMIT = 100;		// the most the chain turns toward the cursor in one piece, degrees
	protected static const int MOVE_INTERVAL_MS = 30;
	protected static const float MARKER_RADIUS = 0.12;
	protected static const int COL_END = 0xFFFFFF00;
	protected static const int COL_NODE = 0xCCFF8800;
	protected static const int COL_RUN = 0xFF55FF55;
	protected static const int COL_RUN_ALT = 0xFF55E0C0;
	protected static const int COL_BAD = 0xFFFF4040;
	protected static const int COL_START = 0xFF00FFFF;
	protected static const float STUB_JOINT = 0.1;			// the half column runs into a neighbour this far (generator: joint 0.1)
	protected static const float TAKEN_RADIUS = 0.85;		// another piece's end this close: the end is joined
	protected static const float TAKEN_HEIGHT = 1.2;
	protected static const float NODE_LIFT = 0.9;			// the cursor ray is tested against the middle of the wall, not its foot
	protected static const float NODE_SHOW_RANGE = 45;
	protected static const int GRID_KEY = 100003;
	protected static const int SCAN_INTERVAL_MS = 1500;
	protected static const int SCAN_REFRESH_MS = 120000;
	protected static const float DRAG_PIXELS = 12;
	protected static const float MIN_RUN = 0.35;			// shortest run to build, metres
	protected static const float MAX_RUN = 160;
	protected static const float TAIL_REACH = 3.6;			// the pieces after this much are searched, the ones before are drawn by lot
	protected static const int TAIL_DEPTH = 4;
	protected static const int SOLVE_ATTEMPTS = 8;
	protected static const int MAX_PIECES = 160;
	protected static const float MAX_GROUND_MISS = 0.8;		// a run to the ground may stop this far from the cursor
	protected static const float PEN_OTHER_KIND = 0.8;
	protected static const float PEN_COLUMN = 2.0;
	protected static const float PEN_TAIL_PIECE = 0.2;
	protected static const float PEN_END_JOINT = 2.0;
	protected static const ResourceName GHOST_MATERIAL = "{5E7A9C31D04B82F6}Assets/Tunnels/TT/Data/TT_GhostPreview.emat";

	protected ref array<ref GZ_DirtWallPiece> m_aPieces = {};
	protected ref array<ref GZ_DirtWallLink> m_aChain = {};
	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_HudPiece;
	protected ref DebugTextScreenSpace m_HudKeys;
	protected IEntity m_Ghost;
	protected int m_iGhostPiece = -1;

	protected int m_iPiece;				// index in m_aPieces
	protected float m_fFreeHeading;		// of the first piece, degrees
	protected bool m_bHeadingSet;
	protected float m_fYawSign = 1;		// which way the editor turns an entity; read back after placing
	protected float m_fMouseX;
	protected float m_fMouseY;
	protected bool m_bHaveMouse;
	protected int m_iLastMove;
	protected vector m_vCursor;			// last point of the ground under the cursor
	protected bool m_bHaveCursor;
	protected IEntitySource m_WatchedSelection;	// the selected entity the tool has already looked at

	// the free ends of the wall pieces in the world
	protected ref array<ref GZ_WallNode> m_aNodes = {};
	protected ref array<bool> m_aNodeFree = {};
	protected ref map<int, ref array<int>> m_Grid = new map<int, ref array<int>>();
	protected ref map<string, int> m_PieceCache = new map<string, int>();	// prefab name -> catalogue index (or -1)
	protected int m_iNodeCount = -1;
	protected int m_iLastScan;
	protected int m_iNodeVersion;
	protected int m_iHoverNode = -1;
	protected string m_sShapeKey;

	// the drag
	protected bool m_bPressed;
	protected bool m_bDragging;
	protected float m_fPressX;
	protected float m_fPressY;
	protected vector m_vPressPoint;
	protected ref GZ_WallNode m_DragNode;	// the end the drag started on (null: started on the ground)
	protected int m_iSeed;
	protected string m_sRunKey;
	protected ref GZ_WallRun m_Run;

	// the run last built, for "another mix"
	protected ref array<IEntitySource> m_aRunMade = {};
	protected ref GZ_WallNode m_RunA;
	protected ref GZ_WallNode m_RunB;
	protected vector m_vRunStart;
	protected vector m_vRunEnd;

	// the search
	protected ref array<int> m_aFill = {};			// catalogue indices a run may use
	protected ref array<float> m_aFillPenalty = {};
	protected ref array<int> m_aPrefix = {};
	protected ref array<int> m_aTail = {};
	protected ref array<int> m_aBest = {};
	protected float m_fBestCost;
	protected float m_fSolveOverlap;
	protected float m_fSolveSlack;
	protected int m_iSolveEnds;				// how many ends of the run are joined to a piece that stands (0 - 2)
	protected bool m_bSolveHasEnd;
	protected bool m_bSolveEndJoint;
	protected int m_iRng;

	// what the ghost shows right now
	protected bool m_bPoseValid;
	protected vector m_vPoseOrigin;
	protected float m_fPoseHeading;

	//------------------------------------------------------------------------------------------------
	//! The settings live in the GZ tool: copy them over (a kit made by hand gets no attribute defaults)
	void Take(GZ_Tool tool)
	{
		m_fOverlap = tool.m_fWallOverlap;
		m_fGateOverlap = tool.m_fWallGateOverlap;
		m_fAngleStep = tool.m_fWallAngleStep;
		m_fStraightSnap = tool.m_fWallStraightSnap;
		m_fAimDistance = tool.m_fWallAimDistance;
		m_fSink = tool.m_fWallSink;
		m_fPickRadius = tool.m_fWallPickRadius;
		m_fFitSlack = tool.m_fWallFitSlack;
		m_bNodeMarkers = tool.m_bWallNodes;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_DirtWallTool()
	{
		DeleteGhost();
	}

	//------------------------------------------------------------------------------------------------
	protected void FillCatalogue()
	{
		if (!m_aPieces.IsEmpty())
			return;

		string dir = "Prefabs/Structures/DirtWall_01/DirtWall_01_";
		m_aPieces.Insert(GZ_DirtWallPiece.Make("LongL", "{A7D99B05EF058AE2}" + dir + "LongL.et", 1.937, GROUP_LONG, 1));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("LongR", "{69FB4108868704FD}" + dir + "LongR.et", 1.937, GROUP_LONG, 2));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("LongBL", "{BF2D5DC81E434271}" + dir + "LongBL.et", 1.784, GROUP_LONG, 1));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("LongBR", "{9EEEB946B29593E9}" + dir + "LongBR.et", 1.784, GROUP_LONG, 2));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("ShortL", "{70B764306E4CCAE2}" + dir + "ShortL.et", 1.501, GROUP_SHORT, 1));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("ShortR", "{CE272D4BA1C22F39}" + dir + "ShortR.et", 1.501, GROUP_SHORT, 2));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("ShortBL", "{D6F01DE2C7BC4214}" + dir + "ShortBL.et", 1.431, GROUP_SHORT, 1));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("ShortBR", "{0B9048723EEDCC3C}" + dir + "ShortBR.et", 1.431, GROUP_SHORT, 2));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("RoundL", "{88A16300D029643B}" + dir + "RoundL.et", 2.117, GROUP_ROUND, 1));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("RoundR", "{8419D92090DDFBE7}" + dir + "RoundR.et", 2.117, GROUP_ROUND, 2));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("XS", "{04F4587C7B739D2D}" + dir + "XS.et", 1.001, GROUP_COLUMN));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("XSB", "{56E134469888A157}" + dir + "XSB.et", 1.093, GROUP_COLUMN));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("XSC", "{A0214D6CE50BBCAB}" + dir + "XSC.et", 1.208, GROUP_COLUMN));
		GZ_DirtWallPiece stub = GZ_DirtWallPiece.Make("XXS", "{E0481AE65BD1B04B}" + dir + "XXS.et", 0.537, GROUP_COLUMN);
		stub.m_bStub = true;
		m_aPieces.Insert(stub);
		m_aPieces.Insert(GZ_DirtWallPiece.Make("Gate", "{C4D83DA85AF79BCC}" + dir + "Gate.et", 3.017, GROUP_GATE, 0, true));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("Gate_USSR", "{FA9AECE7FB03B5AE}" + dir + "Gate_USSR.et", 3.017, GROUP_GATE, 0, true));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("Gate_Wood", "{85E015CC45A8B6AE}" + dir + "Gate_Wood.et", 3.017, GROUP_GATE, 0, true));
		m_aPieces.Insert(GZ_DirtWallPiece.Make("GateWide", "{5044A2B14E4AD957}" + dir + "GateWide.et", 4.782, GROUP_GATE, 0, true));
	}

	//------------------------------------------------------------------------------------------------
	protected static string GroupName(int group)
	{
		if (group == GROUP_LONG)
			return "Long wall";

		if (group == GROUP_SHORT)
			return "Short wall";

		if (group == GROUP_ROUND)
			return "Round wall";

		if (group == GROUP_COLUMN)
			return "Column";

		return "Gate";
	}

	//================================================================================================
	// Tool life
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		// nothing that needs the world here: after a script reload the tool is activated before its world exists
		m_HudPiece = null;
		m_HudKeys = null;
		m_bHaveMouse = false;
		m_bHaveCursor = false;
		m_bHeadingSet = false;
		m_WatchedSelection = null;
		m_aChain.Clear();
		ResetDrag();
		m_aRunMade.Clear();
		m_iNodeCount = -1;
		m_sShapeKey = "";
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		GZ_TunnelPlayHook.s_OnPlay.Insert(HideForPlay);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		DeleteGhost();
		m_Shapes.Clear();
		m_HudPiece = null;
		m_HudKeys = null;
		m_aChain.Clear();
		ResetDrag();
		m_aRunMade.Clear();
		m_aNodes.Clear();
		m_aNodeFree.Clear();
		m_Grid.Clear();
		m_iNodeCount = -1;
		m_sShapeKey = "";
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		DeleteGhost();
		m_Shapes.Clear();
		m_sShapeKey = "";
		m_HudPiece = null;
		m_HudKeys = null;
		ResetDrag();
		m_aRunMade.Clear();
		m_aNodes.Clear();
		m_aNodeFree.Clear();
		m_Grid.Clear();
		m_iNodeCount = -1;
	}

	//------------------------------------------------------------------------------------------------
	protected void HideForPlay()
	{
		OnBeforeUnloadWorld();
	}

	//------------------------------------------------------------------------------------------------
	override void OnLeaveEvent()
	{
		DeleteGhost();
		m_iHoverNode = -1;
		m_sShapeKey = "";
		if (!m_bDragging)
			m_Shapes.Clear();
	}

	//================================================================================================
	// Small helpers
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected static float Wrap(float degrees)
	{
		while (degrees > 180)
			degrees -= 360;

		while (degrees < -180)
			degrees += 360;

		return degrees;
	}

	//------------------------------------------------------------------------------------------------
	protected static vector Dir(float heading)
	{
		float h = heading * Math.DEG2RAD;
		return Vector(Math.Sin(h), 0, Math.Cos(h));
	}

	//------------------------------------------------------------------------------------------------
	protected float Ground(vector at, float fallback)
	{
		float height;
		if (m_API.TryGetTerrainSurfaceY(at[0], at[2], height))
			return height;

		return fallback;
	}

	//------------------------------------------------------------------------------------------------
	//! How far a piece runs into its neighbour: its own joint (the stub is short)
	protected float JointOf(GZ_DirtWallPiece piece)
	{
		if (piece.m_bStub)
			return Math.Min(m_fOverlap, STUB_JOINT);

		return m_fOverlap;
	}

	//------------------------------------------------------------------------------------------------
	//! The overlap at the joint of two pieces: a gate has its own, else the shorter of the two joints
	protected float OverlapOfPieces(GZ_DirtWallPiece a, GZ_DirtWallPiece b)
	{
		if (a.m_bGate || b.m_bGate)
			return m_fGateOverlap;

		return Math.Min(JointOf(a), JointOf(b));
	}

	//------------------------------------------------------------------------------------------------
	protected bool EnsureHud()
	{
		if (m_HudPiece && m_HudKeys)
			return true;

		if (!m_API || !m_API.GetWorld())
			return false;

		m_HudPiece = DebugTextScreenSpace.Create(m_API.GetWorld(), "", DebugTextFlags.FACE_CAMERA, 20, 62, 13, 0xFFFFFFFF, 0xE61B1F27);
		m_HudKeys = DebugTextScreenSpace.Create(m_API.GetWorld(), "", DebugTextFlags.FACE_CAMERA, 20, 84, 12, 0xFFC8D0DC, 0xE61B1F27);
		return m_HudPiece != null && m_HudKeys != null;
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowHud(string note = "")
	{
		if (!EnsureHud())
			return;

		GZ_DirtWallPiece piece = m_aPieces[m_iPiece];
		int inGroup = 0;
		int ofGroup = 0;
		foreach (int i, GZ_DirtWallPiece other : m_aPieces)
		{
			if (other.m_iGroup != piece.m_iGroup)
				continue;

			ofGroup++;
			if (i <= m_iPiece)
				inGroup++;
		}

		string text = string.Format(" Dirt wall: %1 - %2 (%3 of %4)   pieces in this chain: %5 ", GroupName(piece.m_iGroup), piece.m_sName, inGroup, ofGroup, m_aChain.Count());
		if (note != "")
			text = text + "  " + note + " ";

		m_HudPiece.SetText(text);
		m_HudKeys.SetText(" Click/Space place   DRAG end to end / to ground: wall run   Up/Down kind   Left/Right piece   PgUp/PgDn turn start   N/B go on from selected   Backspace back   Esc end chain ");
	}

	//------------------------------------------------------------------------------------------------
	protected void DeleteGhost()
	{
		m_iGhostPiece = -1;
		if (!m_Ghost)
			return;

		// the children first (the gate's frame and doors): RplComponent.DeleteRplEntity left the local copy standing
		// in the viewport, so the ghost stayed behind when the cursor left and a second one came on the way back
		DeleteTree(m_Ghost);
		m_Ghost = null;
	}

	//------------------------------------------------------------------------------------------------
	protected static void DeleteTree(IEntity entity)
	{
		IEntity child = entity.GetChildren();
		while (child)
		{
			IEntity next = child.GetSibling();
			DeleteTree(child);
			child = next;
		}

		delete entity;
	}

	//================================================================================================
	// Poses
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected bool TraceGround(float x, float y)
	{
		vector traceStart, traceEnd, traceDir;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir))
			return m_bHaveCursor;

		m_vCursor = traceEnd;
		m_bHaveCursor = true;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Where the chosen piece would go: origin and heading. False when there is nothing under the cursor yet
	protected bool ComputePose(out vector origin, out float heading)
	{
		if (!m_bHaveCursor)
			return false;

		GZ_DirtWallPiece piece = m_aPieces[m_iPiece];
		if (m_aChain.IsEmpty())
		{
			if (!m_bHeadingSet)
			{
				vector camera[4];
				m_API.GetWorld().GetCamera(m_API.GetWorld().GetCurrentCameraId(), camera);
				vector right = camera[0];
				m_fFreeHeading = Math.Atan2(right[0], right[2]) * Math.RAD2DEG;
				m_bHeadingSet = true;
			}

			heading = m_fFreeHeading;
			origin = m_vCursor;
			origin[1] = LowestGround(origin, heading, piece.m_fBody, m_vCursor[1]);
			return true;
		}

		GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
		vector end = last.m_vEnd;
		heading = last.m_fHeading;
		vector aim = m_vCursor - end;
		aim[1] = 0;
		if (aim.Length() >= m_fAimDistance)
		{
			float wanted = Math.Atan2(aim[0], aim[2]) * Math.RAD2DEG;
			// a cursor behind the end (the wall has grown past it) never turns the wall round: it runs on
			float off = Math.AbsFloat(Wrap(wanted - heading));
			if (off > m_fStraightSnap && off < TURN_LIMIT)
			{
				if (m_fAngleStep > 0.01)
					wanted = Math.Round(wanted / m_fAngleStep) * m_fAngleStep;

				heading = Wrap(wanted);
			}
		}

		float overlap = OverlapOfPieces(m_aPieces[last.m_iPiece], piece);
		origin = end - Dir(heading) * overlap;
		origin[1] = LowestGround(origin, heading, piece.m_fBody, end[1]);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! A piece stands on the lowest of the ground at its start, middle and far end (the foot is buried well below that)
	protected float LowestGround(vector origin, float heading, float body, float fallback)
	{
		vector dir = Dir(heading);
		float low = Ground(origin, fallback);
		low = Math.Min(low, Ground(origin + dir * (body * 0.5), fallback));
		low = Math.Min(low, Ground(origin + dir * body, fallback));
		return low - m_fSink;
	}

	//------------------------------------------------------------------------------------------------
	//! The engine's heading of an entity whose +X runs along `heading`
	protected float EntityYaw(float heading)
	{
		return Wrap(heading - 90);
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowGhost()
	{
		if (!EnsureHud())
			return;

		vector origin;
		float heading;
		m_bPoseValid = ComputePose(origin, heading);
		if (!m_bPoseValid)
		{
			DeleteGhost();
			return;
		}

		m_vPoseOrigin = origin;
		m_fPoseHeading = heading;

		if (!m_Ghost || m_iGhostPiece != m_iPiece)
		{
			DeleteGhost();
			Resource resource = Resource.Load(m_aPieces[m_iPiece].m_Prefab);
			ArmaReforgerScripted game = GetGame();
			if (!resource || !resource.IsValid() || !game)
				return;

			EntitySpawnParams params = new EntitySpawnParams();
			params.TransformMode = ETransformMode.WORLD;
			vector pose[4];
			PoseMatrixInto(origin, heading, pose);
			params.Transform[0] = pose[0];
			params.Transform[1] = pose[1];
			params.Transform[2] = pose[2];
			params.Transform[3] = pose[3];
			m_Ghost = game.SpawnEntityPrefabLocal(resource, m_API.GetWorld(), params);
			if (!m_Ghost)
				return;

			m_iGhostPiece = m_iPiece;
			SCR_Global.SetMaterial(m_Ghost, GHOST_MATERIAL, true);
		}
		else
		{
			vector mat[4];
			PoseMatrixInto(origin, heading, mat);
			m_Ghost.SetWorldTransform(mat);
		}

		DrawMarkers();
	}

	//------------------------------------------------------------------------------------------------
	protected void PoseMatrixInto(vector origin, float heading, out vector mat[4])
	{
		vector dir = Dir(heading);
		mat[0] = dir;
		mat[1] = "0 1 0";
		mat[2] = Vector(-dir[2], 0, dir[0]);	// +Z of the piece, perpendicular to its +X in the engine's handedness
		mat[3] = origin;
	}

	//------------------------------------------------------------------------------------------------
	protected string ShapeKey()
	{
		int cellX = m_vCursor[0] / 12;
		int cellZ = m_vCursor[2] / 12;
		int endX;
		int endZ;
		if (!m_aChain.IsEmpty())
		{
			GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
			endX = last.m_vEnd[0] * 10;
			endZ = last.m_vEnd[2] * 10;
		}

		// string.Format takes at most nine arguments: two parts
		string chainPart = string.Format("%1:%2:%3:%4:%5", m_aChain.Count(), endX, endZ, m_iHoverNode, m_iNodeVersion);
		string viewPart = string.Format("%1:%2:%3:%4", cellX, cellZ, m_bDragging, m_bHaveCursor);
		return chainPart + ":" + viewPart + "|" + m_sRunKey;
	}

	//------------------------------------------------------------------------------------------------
	//! The balls on the free ends near the cursor, the end the chain goes on from, and while dragging the planned run.
	//! Only rebuilt when something in them changed (never per mouse move).
	protected void DrawMarkers()
	{
		string key = ShapeKey();
		if (key == m_sShapeKey)
			return;

		m_sShapeKey = key;
		m_Shapes.Clear();
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		vector lift = Vector(0, 0.15, 0);
		if (!m_aChain.IsEmpty())
		{
			GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
			m_Shapes.AddSphere(last.m_vEnd + lift, MARKER_RADIUS, COL_END, flags);
			m_Shapes.AddArrow(last.m_vEnd + lift, last.m_vEnd + lift + Dir(last.m_fHeading) * 0.8, 0, COL_END, flags);
		}

		if (m_bNodeMarkers && m_bHaveCursor)
		{
			int shown = 0;
			foreach (int n, GZ_WallNode node : m_aNodes)
			{
				if (!m_aNodeFree[n] || n == m_iHoverNode)
					continue;

				if (vector.DistanceXZ(node.m_vPos, m_vCursor) > NODE_SHOW_RANGE)
					continue;

				if (shown >= 200)
					break;

				shown++;
				m_Shapes.AddSphere(node.m_vPos + lift, MARKER_RADIUS * 0.8, COL_NODE, flags);
			}
		}

		if (m_iHoverNode >= 0 && m_iHoverNode < m_aNodes.Count())
		{
			GZ_WallNode hovered = m_aNodes[m_iHoverNode];
			int colour = COL_END;
			if (m_bDragging)
				colour = COL_RUN;

			m_Shapes.AddSphere(hovered.m_vPos + lift, MARKER_RADIUS * 1.4, colour, flags);
			m_Shapes.AddArrow(hovered.m_vPos + lift, hovered.m_vPos + lift + Dir(hovered.m_fHeading) * 0.8, 0, colour, flags);
		}

		if (m_bDragging)
		{
			vector startMark = m_vPressPoint;
			if (m_DragNode)
				startMark = m_DragNode.m_vPos;

			m_Shapes.AddSphere(startMark + lift, MARKER_RADIUS * 1.4, COL_START, flags);
			DrawRun(flags);
		}
	}

	//================================================================================================
	// Placing and taking back
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected IEntitySource CreatePiece(GZ_DirtWallPiece piece, vector origin, float heading)
	{
		IEntitySource src = m_API.CreateEntity(piece.m_Prefab, "", m_API.GetCurrentEntityLayerId(), null, origin, Vector(0, EntityYaw(heading) * m_fYawSign, 0));
		if (!src)
			Print("GZ_DirtWallTool: CreateEntity failed for " + piece.m_Prefab, LogLevel.WARNING);

		return src;
	}

	//------------------------------------------------------------------------------------------------
	//! Reads a placed piece back: if its +X runs the other way the editor turns the other way round (the caller redoes it)
	protected bool CheckSign(IEntitySource src, float heading)
	{
		IEntity entity = m_API.SourceToEntity(src);
		if (!entity)
			return false;

		vector mat[4];
		entity.GetWorldTransform(mat);
		vector along = mat[0];
		along[1] = 0;
		if (vector.Dot(along.Normalized(), Dir(heading)) > 0.9)
			return false;

		m_fYawSign = -m_fYawSign;
		Print(string.Format("GZ_DirtWallTool: the editor turns the other way round (yaw sign %1): redoing", m_fYawSign));
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceHere()
	{
		if (!m_API || !m_API.GetWorld())
			return;

		vector origin;
		float heading;
		if (!ComputePose(origin, heading))
		{
			ShowHud("Point at the ground first");
			return;
		}

		GZ_DirtWallPiece piece = m_aPieces[m_iPiece];
		m_API.BeginEntityAction("Dirt wall: place " + piece.m_sName);
		IEntitySource src = CreatePiece(piece, origin, heading);
		m_API.EndEntityAction();
		if (!src)
		{
			ShowHud("Could not create " + piece.m_sName);
			return;
		}

		if (CheckSign(src, heading))
		{
			m_API.BeginEntityAction("Dirt wall: place " + piece.m_sName + " (rotation fix)");
			m_API.SetVariableValue(src, null, "angleY", (EntityYaw(heading) * m_fYawSign).ToString());
			m_API.EndEntityAction();
		}

		Print("GZ_DirtWallTool: placed " + piece.m_sName);
		GZ_DirtWallLink link = new GZ_DirtWallLink();
		link.m_Src = src;
		link.m_fHeading = heading;
		vector farEnd = origin + Dir(heading) * piece.m_fBody;
		farEnd[1] = origin[1];
		link.m_vEnd = farEnd;
		link.m_bGate = piece.m_bGate;
		link.m_iSide = piece.m_iSide;
		link.m_iGroup = piece.m_iGroup;
		link.m_iPiece = m_iPiece;
		link.m_bJointEnd = piece.m_iSide == 1;		// the far end of a left half is its damaged end
		m_aChain.Insert(link);

		ChooseNext(link);
		RegisterPlaced(src);

		DeleteGhost();
		ShowGhost();
		ShowHud("Placed " + piece.m_sName);
	}

	//------------------------------------------------------------------------------------------------
	//! After a wall piece: the next piece starts where the last one ends, and the two ends have to match: a damaged end
	//! (the far end of a left half, the start of a right half) meets a damaged end, a plain end a plain one. So the right
	//! half follows a left half, a left half follows a right half, in whichever way the chain runs. Any variant of the kind.
	protected void ChooseNext(GZ_DirtWallLink last)
	{
		// columns and gates stay what was chosen: only the wall pieces vary
		if (last.m_iSide == 0)
			return;

		array<int> candidates = {};
		int wantedSide = 1;
		if (last.m_bJointEnd)
			wantedSide = 2;

		foreach (int i, GZ_DirtWallPiece piece : m_aPieces)
		{
			if (piece.m_iGroup != last.m_iGroup)
				continue;

			if (piece.m_iSide != wantedSide)
				continue;

			candidates.Insert(i);
		}

		if (candidates.IsEmpty())
			return;

		m_iPiece = candidates[Math.RandomInt(0, candidates.Count())];
	}

	//------------------------------------------------------------------------------------------------
	protected void TakeBack()
	{
		if (!m_aChain.IsEmpty())
		{
			GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
			m_aChain.Remove(m_aChain.Count() - 1);
			m_API.BeginEntityAction("Dirt wall: take back");
			if (last.m_Src)
				m_API.DeleteEntity(last.m_Src);

			m_API.EndEntityAction();
			m_iNodeCount = -1;
			DeleteGhost();
			ShowGhost();
			ShowHud("Took the last piece back");
			return;
		}

		array<IEntitySource> doomed = {};
		int selected = m_API.GetSelectedEntitiesCount();
		for (int i = 0; i < selected; i++)
		{
			IEntitySource src = m_API.GetSelectedEntity(i);
			if (src && !src.GetParent() && PieceOfSource(src) >= 0)
				doomed.Insert(src);
		}

		if (doomed.IsEmpty())
		{
			ShowHud("Backspace: no piece in the chain, and no loose wall piece is selected (one under a generator or in a compound stays)");
			return;
		}

		m_API.BeginEntityAction("Dirt wall: remove selected");
		foreach (IEntitySource gone : doomed)
			m_API.DeleteEntity(gone);

		m_API.EndEntityAction();
		m_iNodeCount = -1;
		ShowHud(string.Format("Removed %1 wall piece(s)", doomed.Count()));
	}

	//------------------------------------------------------------------------------------------------
	//! Index in the catalogue of the wall piece an entity was made from, -1 for anything else
	protected int PieceOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor; depth++)
		{
			string path = ancestor.GetResourceName();
			foreach (int i, GZ_DirtWallPiece piece : m_aPieces)
			{
				if (path.Contains("/" + piece.m_sFile))
					return i;
			}

			ancestor = ancestor.GetAncestor();
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! A wall piece that was selected before the tool was switched on, or is selected while it is on, shows its next
	//! attachment at once: the ghost sits at the end of the piece that is nearer to the cursor. Pieces of the running
	//! chain do not count, nor does a selection that was already looked at.
	protected void WatchSelection()
	{
		IEntitySource now = null;
		if (m_API.GetSelectedEntitiesCount() == 1)
			now = m_API.GetSelectedEntity(0);

		if (now == m_WatchedSelection)
			return;

		m_WatchedSelection = now;
		if (!now)
			return;

		foreach (GZ_DirtWallLink link : m_aChain)
		{
			if (link.m_Src == now)
				return;
		}

		if (PieceOfSource(now) < 0)
			return;

		ContinueFromSelected(-1, now);
	}

	//------------------------------------------------------------------------------------------------
	//! Go on from the selected piece: from its far end (mode 1), from its start (mode 0), or from the end that is
	//! nearer to the cursor (mode -1). `only` limits it to one selected entity.
	protected void ContinueFromSelected(int mode, IEntitySource only = null)
	{
		int selected = m_API.GetSelectedEntitiesCount();
		for (int i = 0; i < selected; i++)
		{
			IEntitySource src = m_API.GetSelectedEntity(i);
			if (!src)
				continue;

			if (only && src != only)
				continue;

			int index = PieceOfSource(src);
			IEntity entity = m_API.SourceToEntity(src);
			if (index < 0 || !entity)
				continue;

			GZ_DirtWallPiece piece = m_aPieces[index];
			vector mat[4];
			entity.GetWorldTransform(mat);
			vector along = mat[0];
			along[1] = 0;
			along.Normalize();
			bool forward = mode == 1;
			if (mode < 0)
			{
				vector farEnd = mat[3] + along * piece.m_fBody;
				forward = !m_bHaveCursor || vector.DistanceXZ(farEnd, m_vCursor) <= vector.DistanceXZ(mat[3], m_vCursor);
			}

			GZ_WallNode node = MakeNode(src, index, forward);
			if (!node)
				continue;

			ContinueFromNode(node);
			return;
		}

		ShowHud("N / B: select a placed wall piece first");
	}

	//------------------------------------------------------------------------------------------------
	//! Go on from a free end: the ghost sits there, running on along the end's heading
	protected void ContinueFromNode(GZ_WallNode node)
	{
		GZ_DirtWallPiece piece = m_aPieces[node.m_iPiece];
		GZ_DirtWallLink link = new GZ_DirtWallLink();
		link.m_Src = null;		// not one of ours to take back
		link.m_bGate = piece.m_bGate;
		link.m_iSide = piece.m_iSide;
		link.m_iGroup = piece.m_iGroup;
		link.m_iPiece = node.m_iPiece;
		link.m_bJointEnd = node.m_bJoint;
		link.m_fHeading = node.m_fHeading;
		link.m_vEnd = node.m_vPos;

		m_aChain.Clear();
		m_aChain.Insert(link);
		m_iPiece = node.m_iPiece;
		ChooseNext(link);

		DeleteGhost();
		ShowGhost();
		ShowHud("Going on from " + piece.m_sName);
	}

	//================================================================================================
	// Free ends of the pieces in the world
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! One end of a placed piece as it stands now (null when the piece is gone)
	protected GZ_WallNode MakeNode(IEntitySource src, int index, bool atFar)
	{
		IEntity entity = m_API.SourceToEntity(src);
		if (!entity)
			return null;

		vector mat[4];
		entity.GetWorldTransform(mat);
		vector along = mat[0];
		along[1] = 0;
		along.Normalize();
		float heading = Math.Atan2(along[0], along[2]) * Math.RAD2DEG;
		GZ_DirtWallPiece piece = m_aPieces[index];

		GZ_WallNode node = new GZ_WallNode();
		node.m_Src = src;
		node.m_iPiece = index;
		node.m_bFar = atFar;
		vector pos = mat[3];
		if (atFar)
		{
			pos = mat[3] + along * piece.m_fBody;
			pos[1] = mat[3][1];
			node.m_fHeading = heading;
			node.m_bJoint = piece.m_iSide == 1;		// the far end of a left half is its damaged end
		}
		else
		{
			node.m_fHeading = Wrap(heading + 180);
			node.m_bJoint = piece.m_iSide == 2;		// the start of a right half
		}

		node.m_vPos = pos;
		return node;
	}

	//------------------------------------------------------------------------------------------------
	//! The same end again, at the place its piece stands now (the user may have moved it since the scan)
	protected GZ_WallNode RefreshedNode(GZ_WallNode node)
	{
		if (!node || !node.m_Src)
			return null;

		return MakeNode(node.m_Src, node.m_iPiece, node.m_bFar);
	}

	//------------------------------------------------------------------------------------------------
	//! PieceOfSource, remembered by prefab name: a scan looks at every entity of the world
	protected int PieceIndexCached(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		if (!ancestor)
			return -1;

		string key = ancestor.GetResourceName();
		int cached;
		if (!key.IsEmpty() && m_PieceCache.Find(key, cached))
			return cached;

		int found = PieceOfSource(src);
		if (!key.IsEmpty())
			m_PieceCache.Insert(key, found);

		return found;
	}

	//------------------------------------------------------------------------------------------------
	protected void AddToGrid(int index, vector pos)
	{
		int cellX = Math.Floor(pos[0] * 0.5);
		int cellZ = Math.Floor(pos[2] * 0.5);
		int key = cellX * GRID_KEY + cellZ;
		array<int> cell;
		if (!m_Grid.Find(key, cell))
		{
			cell = new array<int>();
			m_Grid.Insert(key, cell);
		}

		cell.Insert(index);
	}

	//------------------------------------------------------------------------------------------------
	//! Looks at every entity of the world once: the wall pieces, and which of their ends are still free
	protected void ScanNodes()
	{
		m_aNodes.Clear();
		m_aNodeFree.Clear();
		m_Grid.Clear();
		int started = System.GetTickCount();
		int count = m_API.GetEditorEntityCount();
		m_iNodeCount = count;
		m_iLastScan = started;
		m_iNodeVersion++;
		int pieces = 0;
		for (int e = 0; e < count; e++)
		{
			IEntitySource src = m_API.GetEditorEntity(e);
			if (!src)
				continue;		// pieces under a wall generator or in a compound count too

			int index = PieceIndexCached(src);
			if (index < 0)
				continue;

			pieces++;
			for (int endIndex = 0; endIndex < 2; endIndex++)
			{
				GZ_WallNode node = MakeNode(src, index, endIndex == 1);
				if (!node)
					continue;

				AddToGrid(m_aNodes.Count(), node.m_vPos);
				m_aNodes.Insert(node);
			}
		}

		int open = 0;
		foreach (int n, GZ_WallNode scanned : m_aNodes)
		{
			bool isFree = NodeIsFree(n);
			m_aNodeFree.Insert(isFree);
			if (isFree)
				open++;
		}

		m_sShapeKey = "";
		Print(string.Format("GZ_DirtWallTool: %1 entities scanned, %2 wall pieces, %3 free ends, %4 ms", count, pieces, open, System.GetTickCount() - started));
	}

	//------------------------------------------------------------------------------------------------
	//! A piece the tool has just placed joins the picture without a scan of the whole world
	protected void RegisterPlaced(IEntitySource src)
	{
		if (m_iNodeCount < 0)
			return;		// a full scan is due and will find it

		int index = PieceIndexCached(src);
		if (index < 0)
			return;

		array<int> added = {};
		for (int endIndex = 0; endIndex < 2; endIndex++)
		{
			GZ_WallNode node = MakeNode(src, index, endIndex == 1);
			if (!node)
				continue;

			int at = m_aNodes.Count();
			AddToGrid(at, node.m_vPos);
			m_aNodes.Insert(node);
			m_aNodeFree.Insert(true);
			added.Insert(at);
		}

		foreach (int fresh : added)
		{
			RefreshFreeAround(fresh);
		}

		m_iNodeCount = m_API.GetEditorEntityCount();
		m_iNodeVersion++;
		m_sShapeKey = "";
	}

	//------------------------------------------------------------------------------------------------
	//! Works out again which ends round one of them are free
	protected void RefreshFreeAround(int index)
	{
		GZ_WallNode node = m_aNodes[index];
		int cellX = Math.Floor(node.m_vPos[0] * 0.5);
		int cellZ = Math.Floor(node.m_vPos[2] * 0.5);
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				array<int> cell;
				if (!m_Grid.Find((cellX + dx) * GRID_KEY + cellZ + dz, cell))
					continue;

				foreach (int other : cell)
				{
					m_aNodeFree.Set(other, NodeIsFree(other));
				}
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Is no other piece's end sitting at this one? (a joined end has its neighbour's end one joint overlap away)
	protected bool NodeIsFree(int index)
	{
		GZ_WallNode node = m_aNodes[index];
		int cellX = Math.Floor(node.m_vPos[0] * 0.5);
		int cellZ = Math.Floor(node.m_vPos[2] * 0.5);
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				array<int> cell;
				if (!m_Grid.Find((cellX + dx) * GRID_KEY + cellZ + dz, cell))
					continue;

				foreach (int other : cell)
				{
					GZ_WallNode neighbour = m_aNodes[other];
					if (neighbour.m_Src == node.m_Src)
						continue;

					if (Math.AbsFloat(neighbour.m_vPos[1] - node.m_vPos[1]) > TAKEN_HEIGHT)
						continue;

					if (vector.DistanceXZ(neighbour.m_vPos, node.m_vPos) < TAKEN_RADIUS)
						return false;
				}
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Rescans when pieces came or went (at most every 1.5 s), now and then anyway (a piece may have been moved), and
	//! finds the free end under the cursor
	protected void UpdateNodes(float x, float y)
	{
		if (!m_bDragging)
		{
			int now = System.GetTickCount();
			int count = m_API.GetEditorEntityCount();
			if (m_iNodeCount < 0 || (count != m_iNodeCount && now - m_iLastScan > SCAN_INTERVAL_MS) || now - m_iLastScan > SCAN_REFRESH_MS)
				ScanNodes();
		}

		UpdateNodeHover(x, y);
	}

	//------------------------------------------------------------------------------------------------
	//! The free end the cursor ray passes nearest to (within the pick radius), -1 for none
	protected void UpdateNodeHover(float x, float y)
	{
		m_iHoverNode = -1;
		if (m_aNodes.IsEmpty())
			return;

		vector traceStart, traceEnd, traceDir;
		m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir);
		vector rayEnd = traceStart + traceDir * 2000;
		float reachSq = m_fPickRadius * m_fPickRadius;
		float bestScore = 1000000;
		vector lift = Vector(0, NODE_LIFT, 0);
		foreach (int n, GZ_WallNode node : m_aNodes)
		{
			if (!m_aNodeFree[n])
				continue;

			float distSq = Math3D.PointLineSegmentDistanceSqr(node.m_vPos + lift, traceStart, rayEnd);
			if (distSq > reachSq)
				continue;

			// of two ends the ray passes about equally near, the one nearer to the camera
			float score = Math.Sqrt(distSq) + 0.01 * vector.Distance(traceStart, node.m_vPos);
			if (score >= bestScore)
				continue;

			m_iHoverNode = n;
			bestScore = score;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The free end under the cursor, unless it is on the piece the drag started on
	protected GZ_WallNode HoveredEnd()
	{
		if (m_iHoverNode < 0 || m_iHoverNode >= m_aNodes.Count())
			return null;

		GZ_WallNode node = m_aNodes[m_iHoverNode];
		if (m_DragNode && node.m_Src == m_DragNode.m_Src)
			return null;

		return node;
	}

	//================================================================================================
	// The drag
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void ResetDrag()
	{
		m_bPressed = false;
		m_bDragging = false;
		m_DragNode = null;
		m_Run = null;
		m_sRunKey = "";
		m_sShapeKey = "";
	}

	//------------------------------------------------------------------------------------------------
	protected void StartDrag()
	{
		m_bDragging = true;
		DeleteGhost();
		m_iSeed = Math.RandomInt(1, 60000);
		m_sRunKey = "";
		m_Run = null;
		m_sShapeKey = "";
	}

	//------------------------------------------------------------------------------------------------
	//! Plans the run to the cursor (or the free end under it) while the button is down; only when the target moved
	protected string RunKey(GZ_WallNode target)
	{
		if (target)
			return string.Format("%1:n%2:%3", m_iSeed, m_iHoverNode, m_iNodeVersion);

		int gx = Math.Round(m_vCursor[0] * 4);
		int gz = Math.Round(m_vCursor[2] * 4);
		return string.Format("%1:g%2:%3", m_iSeed, gx, gz);
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateRunPreview()
	{
		GZ_WallNode target = HoveredEnd();
		string key = RunKey(target);
		if (key == m_sRunKey)
			return;

		m_sRunKey = key;
		m_Run = PlanRun(m_DragNode, m_vPressPoint, target, m_vCursor, m_iSeed);
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowRunHud()
	{
		if (!EnsureHud())
			return;

		string text = " Wall run: ... ";
		if (m_Run)
		{
			if (m_Run.m_sFail != "")
			{
				text = " Wall run: NOT possible, " + m_Run.m_sFail + " ";
			}
			else
			{
				float pushedCm = Math.AbsFloat(m_Run.m_fAdjust) * 100;
				float lengthM = m_Run.m_fLength;
				text = string.Format(" Wall run: %1 pieces, %2 m, joints %3 %4 cm ", m_Run.m_aSteps.Count(), lengthM.ToString(-1, 1), AdjustWord(m_Run.m_fAdjust), pushedCm.ToString(-1, 0));
				if (Math.AbsFloat(m_Run.m_fMissed) > 0.02)
				{
					float missCm = m_Run.m_fMissed * 100;
					text = text + string.Format(" (far end %1 cm off the cursor) ", missCm.ToString(-1, 0));
				}
			}
		}

		m_HudPiece.SetText(text);
		m_HudKeys.SetText(" Release: build the run   Space: another mix   Esc: cancel   (drop on an orange ball to join that end, anywhere else to stop on the ground) ");
	}

	//------------------------------------------------------------------------------------------------
	protected static string AdjustWord(float adjust)
	{
		if (adjust > 0.005)
			return "pushed in by";

		if (adjust < -0.005)
			return "pulled apart by";

		return "as the generator makes them, off by";
	}

	//------------------------------------------------------------------------------------------------
	//! The button went up after a drag: build the run between where it started and where it ended
	protected void FinishDrag()
	{
		GZ_WallNode a;
		if (m_DragNode)
		{
			a = RefreshedNode(m_DragNode);
			if (!a)
			{
				ResetDrag();
				Refresh("The wall piece the drag started on is gone");
				return;
			}
		}

		GZ_WallNode hovered = HoveredEnd();
		GZ_WallNode b;
		if (hovered)
			b = RefreshedNode(hovered);

		// what was shown while dragging is what gets built, unless the ends have been moved since the scan
		bool sameAsPreview = m_Run != null && m_sRunKey == RunKey(hovered);
		if (sameAsPreview && m_DragNode && a && vector.Distance(a.m_vPos, m_DragNode.m_vPos) > 0.02)
			sameAsPreview = false;

		if (sameAsPreview && hovered && b && vector.Distance(b.m_vPos, hovered.m_vPos) > 0.02)
			sameAsPreview = false;

		GZ_WallRun shown = m_Run;
		vector startPoint = m_vPressPoint;
		vector endPoint = m_vCursor;
		int seed = m_iSeed;
		ResetDrag();

		GZ_WallRun run = shown;
		if (!sameAsPreview)
			run = PlanRun(a, startPoint, b, endPoint, seed);

		if (run.m_sFail != "")
		{
			Refresh("No run: " + run.m_sFail);
			return;
		}

		m_RunA = a;
		m_RunB = b;
		m_vRunStart = startPoint;
		m_vRunEnd = endPoint;
		PlaceRun(run, false);
	}

	//------------------------------------------------------------------------------------------------
	//! A click (no drag): on a free end it goes on from there, anywhere else it places the ghost
	protected void ClickAt()
	{
		GZ_WallNode node = m_DragNode;
		m_DragNode = null;
		if (node && !ChainEndsAt(node.m_vPos))
		{
			GZ_WallNode fresh = RefreshedNode(node);
			if (fresh)
			{
				ContinueFromNode(fresh);
				return;
			}
		}

		PlaceHere();
	}

	//------------------------------------------------------------------------------------------------
	protected bool ChainEndsAt(vector pos)
	{
		if (m_aChain.IsEmpty())
			return false;

		GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
		return vector.DistanceXZ(last.m_vEnd, pos) < 0.5;
	}

	//------------------------------------------------------------------------------------------------
	//! Puts the run into the world (one undo step) and selects it, so Backspace removes it. again: replaces the one built last
	protected void PlaceRun(GZ_WallRun run, bool again)
	{
		m_API.BeginEntityAction(string.Format("Dirt wall: run of %1 pieces", run.m_aSteps.Count()));
		if (again)
		{
			foreach (IEntitySource old : m_aRunMade)
			{
				m_API.DeleteEntity(old);
			}
		}

		m_aRunMade.Clear();
		foreach (GZ_WallStep step : run.m_aSteps)
		{
			IEntitySource src = CreatePiece(m_aPieces[step.m_iPiece], step.m_vOrigin, step.m_fHeading);
			if (src)
				m_aRunMade.Insert(src);
		}

		m_API.EndEntityAction();
		if (m_aRunMade.IsEmpty())
		{
			Refresh("Could not create the pieces of the run");
			return;
		}

		// the editor's turning direction, if this session has not settled it yet: the pieces all stand the same way
		if (CheckSign(m_aRunMade[0], run.m_fHeading))
		{
			m_API.BeginEntityAction("Dirt wall: run (rotation fix)");
			foreach (IEntitySource turned : m_aRunMade)
			{
				m_API.SetVariableValue(turned, null, "angleY", (EntityYaw(run.m_fHeading) * m_fYawSign).ToString());
			}

			m_API.EndEntityAction();
		}

		m_API.ClearEntitySelection();
		foreach (int s, IEntitySource selected : m_aRunMade)
		{
			if (s == 0)
				m_API.SetEntitySelection(selected);
			else
				m_API.AddToEntitySelection(selected);
		}

		m_aChain.Clear();
		if (again)
		{
			m_iNodeCount = -1;		// pieces went: a full scan on the next mouse move
		}
		else
		{
			foreach (IEntitySource placed : m_aRunMade)
			{
				RegisterPlaced(placed);
			}
		}

		m_sShapeKey = "";
		string joints = AdjustWord(run.m_fAdjust);
		float pushedCm = Math.AbsFloat(run.m_fAdjust) * 100;
		float lengthM = run.m_fLength;
		Print(string.Format("GZ_DirtWallTool: run of %1 pieces, %2 m, joints %3 %4 cm", m_aRunMade.Count(), lengthM.ToString(-1, 1), joints, pushedCm.ToString(-1, 1)));
		Refresh(string.Format("Run of %1 pieces, %2 m, joints %3 %4 cm. Space: another mix, Backspace: remove it", m_aRunMade.Count(), lengthM.ToString(-1, 1), joints, pushedCm.ToString(-1, 0)));
	}

	//------------------------------------------------------------------------------------------------
	//! Space after a run: the same two ends, another mix of pieces
	protected void RerollRun()
	{
		foreach (IEntitySource made : m_aRunMade)
		{
			if (!m_API.SourceToEntity(made))
			{
				m_aRunMade.Clear();
				Refresh("The run has been changed since: drag again");
				return;
			}
		}

		GZ_WallNode a;
		if (m_RunA)
		{
			a = RefreshedNode(m_RunA);
			if (!a)
			{
				m_aRunMade.Clear();
				Refresh("The piece the run started on is gone: drag again");
				return;
			}
		}

		GZ_WallNode b;
		if (m_RunB)
		{
			b = RefreshedNode(m_RunB);
			if (!b)
			{
				m_aRunMade.Clear();
				Refresh("The piece the run ended on is gone: drag again");
				return;
			}
		}

		int seed = Math.RandomInt(1, 60000);
		GZ_WallRun run = PlanRun(a, m_vRunStart, b, m_vRunEnd, seed);
		if (run.m_sFail != "")
		{
			Refresh("No other run: " + run.m_sFail);
			return;
		}

		m_RunA = a;
		m_RunB = b;
		PlaceRun(run, true);
	}

	//------------------------------------------------------------------------------------------------
	//! The planned run as lines: along the foot and the top of every piece, a ball at each far end
	protected void DrawRun(ShapeFlags flags)
	{
		if (!m_Run)
			return;

		vector lift = Vector(0, 0.2, 0);
		if (m_Run.m_sFail != "")
		{
			m_Shapes.AddLine(m_Run.m_vFrom + lift, m_Run.m_vTo + lift, COL_BAD, flags);
			m_Shapes.AddSphere(m_Run.m_vTo + lift, MARKER_RADIUS, COL_BAD, flags);
			return;
		}

		bool tall = m_Run.m_aSteps.Count() <= 40;
		vector top = Vector(0, 1.6, 0);
		foreach (int s, GZ_WallStep step : m_Run.m_aSteps)
		{
			GZ_DirtWallPiece piece = m_aPieces[step.m_iPiece];
			vector footStart = step.m_vOrigin + lift;
			vector footEnd = step.m_vOrigin + Dir(step.m_fHeading) * piece.m_fBody + lift;
			int colour = COL_RUN;
			if (s % 2 == 1)
				colour = COL_RUN_ALT;

			m_Shapes.AddLine(footStart, footEnd, colour, flags);
			m_Shapes.AddSphere(footEnd, 0.07, colour, flags);
			if (tall)
			{
				m_Shapes.AddLine(footStart + top, footEnd + top, colour, flags);
				m_Shapes.AddLine(footStart, footStart + top, colour, flags);
			}
		}
	}

	//================================================================================================
	// Planning a run: which pieces, in which order, how far each runs into the next
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected int NextRandom(int count)
	{
		// a small generator of our own: a preview has to come out the same every time it is planned with one seed
		m_iRng = (m_iRng * 75 + 74) % 65537;
		return (m_iRng * count) / 65537;
	}

	//------------------------------------------------------------------------------------------------
	//! How far a run runs into the piece that stands at an end
	protected float EndOverlap(GZ_WallNode node)
	{
		GZ_DirtWallPiece piece = m_aPieces[node.m_iPiece];
		if (piece.m_bGate)
			return m_fGateOverlap;

		return JointOf(piece);
	}

	//------------------------------------------------------------------------------------------------
	//! The pieces a run may use: the chosen kind first, the other wall kinds a little less willingly, columns last. The gates
	//! and the half column (a stub that fills a gap, not a wall) are never used.
	protected void PrepareFill(int primaryGroup)
	{
		m_aFill.Clear();
		m_aFillPenalty.Clear();
		foreach (int i, GZ_DirtWallPiece piece : m_aPieces)
		{
			if (piece.m_bGate || piece.m_bStub)
				continue;

			float penalty = 0;
			if (piece.m_iGroup == GROUP_COLUMN)
				penalty = PEN_COLUMN;
			else if (piece.m_iGroup != primaryGroup)
				penalty = PEN_OTHER_KIND;

			m_aFill.Insert(i);
			m_aFillPenalty.Insert(penalty);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! needSide 2: the piece starts at a damaged end, so it has to be a right half; 0: a plain end, a left half or a column
	protected bool SideAllowed(GZ_DirtWallPiece piece, int needSide)
	{
		if (needSide == 2)
			return piece.m_iSide == 2;

		return piece.m_iSide != 2;
	}

	//------------------------------------------------------------------------------------------------
	//! What the next piece has to be after this one: a left half ends damaged, so a right half follows
	protected int SideAfter(GZ_DirtWallPiece piece)
	{
		if (piece.m_iSide == 1)
			return 2;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! A random piece of the chosen kind that may come next (not the one before, if there is a choice)
	protected int PickPrimary(int needSide, int previous)
	{
		array<int> options = {};
		foreach (int f, int index : m_aFill)
		{
			if (m_aFillPenalty[f] > 0.01)
				continue;

			if (!SideAllowed(m_aPieces[index], needSide))
				continue;

			options.Insert(index);
		}

		if (options.IsEmpty())
			return -1;

		if (options.Count() > 1)
			options.RemoveItem(previous);

		return options[NextRandom(options.Count())];
	}

	//------------------------------------------------------------------------------------------------
	//! Finds the pieces for a run. `target` is the sum of (length - joint overlap) of the pieces to reach; the joints may
	//! give by the slack each. The first stretch is drawn by lot from the chosen kind, the last few pieces (which decide
	//! the fit) are searched for the best one. The best of a number of attempts is kept in m_aBest.
	protected bool Solve(float target, int startSide, int seed)
	{
		m_iRng = seed % 65537;
		if (m_iRng < 1)
			m_iRng = 1;

		m_aBest.Clear();
		m_fBestCost = 1000000;
		for (int attempt = 0; attempt < SOLVE_ATTEMPTS; attempt++)
		{
			m_aPrefix.Clear();
			float remaining = target;
			int previous = -1;
			int need = startSide;
			while (remaining > TAIL_REACH && m_aPrefix.Count() < MAX_PIECES)
			{
				int pick = PickPrimary(need, previous);
				if (pick < 0)
					break;

				GZ_DirtWallPiece chosen = m_aPieces[pick];
				m_aPrefix.Insert(pick);
				remaining -= chosen.m_fBody - m_fSolveOverlap;
				previous = pick;
				need = SideAfter(chosen);
			}

			if (remaining > TAIL_REACH)
				break;

			m_aTail.Clear();
			SearchTail(remaining, 0, previous, need, 0, m_aTail);
		}

		return !m_aBest.IsEmpty();
	}

	//------------------------------------------------------------------------------------------------
	//! Tries every piece that may come next, up to TAIL_DEPTH of them, and keeps the cheapest way to fit
	protected void SearchTail(float remaining, int depth, int previous, int need, float cost, array<int> tail)
	{
		foreach (int f, int index : m_aFill)
		{
			GZ_DirtWallPiece piece = m_aPieces[index];
			if (!SideAllowed(piece, need))
				continue;

			if (index == previous && m_aFill.Count() > 4)
				continue;

			float rem = remaining - (piece.m_fBody - m_fSolveOverlap);
			float spent = cost + m_aFillPenalty[f] + PEN_TAIL_PIECE;
			if (spent >= m_fBestCost)
				continue;

			tail.Insert(index);
			EvaluateTail(rem, m_aPrefix.Count() + tail.Count(), piece, spent);
			if (depth + 1 < TAIL_DEPTH && rem > 0.25)
				SearchTail(rem, depth + 1, index, SideAfter(piece), spent, tail);

			tail.Remove(tail.Count() - 1);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The pieces so far (prefix and tail) leave `rem` metres over (+) or short (-): can the joints take that up? If so and
	//! it is the cheapest so far, remember it
	protected void EvaluateTail(float rem, int total, GZ_DirtWallPiece last, float cost)
	{
		int joints = total - 1 + m_iSolveEnds;
		float tolerance = joints * m_fSolveSlack;
		float absorbed = Math.Clamp(rem, -tolerance, tolerance);
		float residual = Math.AbsFloat(rem - absorbed);
		if (m_bSolveHasEnd)
		{
			// an end that is joined to a piece has to meet it exactly
			if (residual > 0.005)
				return;
		}
		else
		{
			// a run to the ground may stop a little short of or beyond the cursor
			if (residual > MAX_GROUND_MISS)
				return;

			cost += 6 * residual;
		}

		if (joints > 0)
			cost += 10 * Math.AbsFloat(absorbed) / joints;

		// the far end meets whatever is there: damaged with damaged, plain with plain
		if ((last.m_iSide == 1) != m_bSolveEndJoint)
			cost += PEN_END_JOINT;

		cost += 0.0005 * NextRandom(100);
		if (cost >= m_fBestCost)
			return;

		m_fBestCost = cost;
		m_aBest.Clear();
		foreach (int fromPrefix : m_aPrefix)
		{
			m_aBest.Insert(fromPrefix);
		}

		foreach (int fromTail : m_aTail)
		{
			m_aBest.Insert(fromTail);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A straight run from one point (a free end, or the ground) to another: where every piece stands. Nothing that stands
	//! is moved: the pieces start/stop `joint overlap` inside the ends, and what is left over is spread over all the joints.
	//! a / b: the free ends the run is to join (null: the ground at startPoint / endPoint).
	protected GZ_WallRun PlanRun(GZ_WallNode a, vector startPoint, GZ_WallNode b, vector endPoint, int seed)
	{
		GZ_WallRun run = new GZ_WallRun();
		vector p0 = startPoint;
		if (a)
			p0 = a.m_vPos;

		vector p1 = endPoint;
		if (b)
			p1 = b.m_vPos;

		run.m_vFrom = p0;
		run.m_vTo = p1;
		if (a && b && a.m_Src == b.m_Src)
		{
			run.m_sFail = "both ends are of the same piece";
			return run;
		}

		vector span = p1 - p0;
		span[1] = 0;
		float length = span.Length();
		if (length < MIN_RUN)
		{
			run.m_sFail = "the ends are too close for a piece";
			return run;
		}

		if (length > MAX_RUN)
		{
			run.m_sFail = string.Format("%1 m is more than the %2 m of a run", Math.Round(length), Math.Round(MAX_RUN));
			return run;
		}

		float heading = Math.Atan2(span[0], span[2]) * Math.RAD2DEG;
		if (a && !b)
		{
			// like the chain: near the end's own heading the run goes straight on, else it turns in steps
			if (Math.AbsFloat(Wrap(heading - a.m_fHeading)) <= m_fStraightSnap)
				heading = a.m_fHeading;
			else if (m_fAngleStep > 0.01)
				heading = Wrap(Math.Round(heading / m_fAngleStep) * m_fAngleStep);

			length = vector.Dot(span, Dir(heading));
			if (length < MIN_RUN)
			{
				run.m_sFail = "the ground point lies behind the end";
				return run;
			}

			p1 = p0 + Dir(heading) * length;
			run.m_vTo = p1;
		}

		run.m_fHeading = heading;
		if (a)
		{
			float turnA = Math.AbsFloat(Wrap(heading - a.m_fHeading));
			if (turnA > TURN_LIMIT)
			{
				run.m_sFail = string.Format("it would turn %1 degrees at its start (at most %2): this end points elsewhere", Math.Round(turnA), Math.Round(TURN_LIMIT));
				return run;
			}
		}

		if (b)
		{
			float turnB = Math.AbsFloat(Wrap(heading + 180 - b.m_fHeading));
			if (turnB > TURN_LIMIT)
			{
				run.m_sFail = string.Format("that end faces away from the run (%1 degrees off): take its other end, or come from the other side", Math.Round(turnB));
				return run;
			}
		}

		int primary = m_aPieces[m_iPiece].m_iGroup;
		if (primary > GROUP_ROUND)
			primary = GROUP_LONG;

		float startOverlap = 0;
		float endOverlap = 0;
		int startSide = 0;
		bool endJoint = false;
		m_iSolveEnds = 0;
		m_fSolveOverlap = m_fOverlap;
		m_fSolveSlack = Math.Max(m_fFitSlack, 0);
		m_bSolveHasEnd = b != null;
		if (a)
		{
			startOverlap = EndOverlap(a);
			m_iSolveEnds++;
			if (a.m_bJoint)
				startSide = 2;		// a damaged end: the run starts with the damaged start of a right half
		}

		if (b)
		{
			endOverlap = EndOverlap(b);
			m_iSolveEnds++;
			endJoint = b.m_bJoint;
		}

		m_bSolveEndJoint = endJoint;
		PrepareFill(primary);
		float target = length + startOverlap + endOverlap - m_fOverlap;
		if (!Solve(target, startSide, seed))
		{
			float slackCm = m_fSolveSlack * 100;
			run.m_sFail = string.Format("no mix of pieces fits %1 m (each joint may give %2 cm)", length.ToString(-1, 2), slackCm.ToString(-1, 0));
			return run;
		}

		// the layout: the sum of the pieces minus all the overlaps is the length; the difference is spread over the joints
		int count = m_aBest.Count();
		float sumBody = 0;
		foreach (int used : m_aBest)
		{
			sumBody += m_aPieces[used].m_fBody;
		}

		float error = sumBody - startOverlap - endOverlap - (count - 1) * m_fOverlap - length;
		int joints = count - 1 + m_iSolveEnds;
		float tolerance = joints * m_fSolveSlack;
		float absorbed = Math.Clamp(error, -tolerance, tolerance);
		float delta = 0;
		if (joints > 0)
			delta = absorbed / joints;

		run.m_fAdjust = delta;
		run.m_fMissed = error - absorbed;
		run.m_fLength = sumBody - (count - 1) * (m_fOverlap + delta);

		vector dir = Dir(heading);
		float along = 0;
		if (a)
			along = -(startOverlap + delta);

		foreach (int usedPiece : m_aBest)
		{
			GZ_DirtWallPiece piece = m_aPieces[usedPiece];
			GZ_WallStep step = new GZ_WallStep();
			step.m_iPiece = usedPiece;
			step.m_fHeading = heading;
			vector origin = p0 + dir * along;
			origin[1] = LowestGround(origin, heading, piece.m_fBody, p0[1]);
			step.m_vOrigin = origin;
			run.m_aSteps.Insert(step);
			along += piece.m_fBody - (m_fOverlap + delta);
		}

		return run;
	}

	//================================================================================================
	// Events
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	override void OnMouseMoveEvent(float x, float y)
	{
		FillCatalogue();
		m_fMouseX = x;
		m_fMouseY = y;
		m_bHaveMouse = true;
		int now = System.GetTickCount();
		if (now - m_iLastMove < MOVE_INTERVAL_MS)
			return;

		m_iLastMove = now;
		if (!EnsureHud())
			return;

		TraceGround(x, y);
		UpdateNodes(x, y);
		if (m_bPressed && !m_bDragging && m_bHaveCursor && Math.AbsFloat(x - m_fPressX) + Math.AbsFloat(y - m_fPressY) > DRAG_PIXELS)
			StartDrag();

		if (m_bDragging)
		{
			UpdateRunPreview();
			DrawMarkers();
			ShowRunHud();
			return;
		}

		WatchSelection();
		ShowGhost();
		string note = "";
		if (m_iHoverNode >= 0 && m_iHoverNode < m_aNodes.Count())
			note = "Free end of " + m_aPieces[m_aNodes[m_iHoverNode].m_iPiece].m_sName + ": click to go on from it, drag to another end or to the ground for a run";

		ShowHud(note);
	}

	//------------------------------------------------------------------------------------------------
	//! The press only notes where it was: a click places on release, a drag builds a run
	override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		int flags = buttons;
		if ((flags & 1) == 0)
			return;

		FillCatalogue();
		m_fMouseX = x;
		m_fMouseY = y;
		m_bHaveMouse = true;
		TraceGround(x, y);
		UpdateNodes(x, y);
		m_aRunMade.Clear();
		m_bPressed = true;
		m_bDragging = false;
		m_fPressX = x;
		m_fPressY = y;
		m_vPressPoint = m_vCursor;
		m_DragNode = null;
		if (m_iHoverNode >= 0 && m_iHoverNode < m_aNodes.Count())
			m_DragNode = m_aNodes[m_iHoverNode];
	}

	//------------------------------------------------------------------------------------------------
	override void OnMouseReleaseEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		if (!m_bPressed)
			return;

		bool dragged = m_bDragging;
		m_bPressed = false;
		m_bDragging = false;
		m_fMouseX = x;
		m_fMouseY = y;
		m_bHaveMouse = true;
		TraceGround(x, y);
		UpdateNodeHover(x, y);
		if (dragged)
		{
			FinishDrag();
			return;
		}

		ClickAt();
	}

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		FillCatalogue();
		if (m_bHaveMouse)
			WatchSelection();

		if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
		{
			if (isAutoRepeat)
				return;

			if (m_bDragging)
			{
				// another mix for the run being dragged
				m_iSeed = Math.RandomInt(1, 60000);
				m_sRunKey = "";
				UpdateRunPreview();
				DrawMarkers();
				ShowRunHud();
				return;
			}

			if (key == KeyCode.KC_SPACE && !m_aRunMade.IsEmpty())
			{
				RerollRun();
				return;
			}

			m_aRunMade.Clear();
			if (m_bHaveMouse)
				TraceGround(m_fMouseX, m_fMouseY);

			PlaceHere();
			return;
		}

		// any other key ends "another mix": Backspace then takes the selected run away
		m_aRunMade.Clear();
		if (key == KeyCode.KC_LEFT)
			StepPiece(-1);
		else if (key == KeyCode.KC_RIGHT)
			StepPiece(1);
		else if (key == KeyCode.KC_UP)
			StepGroup(-1);
		else if (key == KeyCode.KC_DOWN)
			StepGroup(1);
		else if (key == KeyCode.KC_PRIOR)
			TurnFirst(TURN_STEP);
		else if (key == KeyCode.KC_NEXT)
			TurnFirst(-TURN_STEP);
		else if (key == KeyCode.KC_BACK)
			TakeBack();
		else if (key == KeyCode.KC_N)
			ContinueFromSelected(1);
		else if (key == KeyCode.KC_B)
			ContinueFromSelected(0);
		else if (key == KeyCode.KC_ESCAPE)
			EndChain();
	}

	//------------------------------------------------------------------------------------------------
	protected void Refresh(string note = "")
	{
		if (m_bHaveMouse)
			TraceGround(m_fMouseX, m_fMouseY);

		ShowGhost();
		ShowHud(note);
	}

	//------------------------------------------------------------------------------------------------
	protected void StepPiece(int dir)
	{
		int group = m_aPieces[m_iPiece].m_iGroup;
		int count = m_aPieces.Count();
		for (int n = 1; n <= count; n++)
		{
			int next = (m_iPiece + dir * n + count * count) % count;
			if (m_aPieces[next].m_iGroup == group)
			{
				m_iPiece = next;
				break;
			}
		}

		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void StepGroup(int dir)
	{
		int group = (m_aPieces[m_iPiece].m_iGroup + dir + GROUP_COUNT) % GROUP_COUNT;
		array<int> inGroup = {};
		foreach (int i, GZ_DirtWallPiece piece : m_aPieces)
		{
			if (piece.m_iGroup == group)
				inGroup.Insert(i);
		}

		if (!inGroup.IsEmpty())
		{
			m_iPiece = inGroup[0];
			if (m_aPieces[m_iPiece].m_iSide != 0)
				m_iPiece = inGroup[Math.RandomInt(0, inGroup.Count())];
		}

		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void TurnFirst(float degrees)
	{
		if (!m_aChain.IsEmpty())
		{
			Refresh("Page Up / Down only turn the first piece: Esc ends the chain, the cursor aims the rest");
			return;
		}

		m_fFreeHeading = Wrap(m_fFreeHeading + degrees);
		m_bHeadingSet = true;
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void EndChain()
	{
		if (m_bPressed || m_bDragging)
		{
			ResetDrag();
			Refresh("Run cancelled");
			return;
		}

		if (m_aChain.IsEmpty())
		{
			m_API.ClearEntitySelection();
			return;
		}

		m_aChain.Clear();
		m_Shapes.Clear();
		Refresh("Chain ended");
	}
}
#endif
