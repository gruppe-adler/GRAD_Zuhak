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
	protected static const int SCAN_REFRESH_MS = 15000;
	protected static const float DRAG_PIXELS = 12;
	protected static const float MIN_RUN = 0.35;			// shortest run to build, metres
	protected static const float MAX_RUN = 160;
	protected static const float TAIL_REACH = 3.6;			// the pieces after this much are searched, the ones before are drawn by lot
	protected static const int TAIL_DEPTH = 4;
	protected static const int SOLVE_ATTEMPTS = 24;
	protected static const int MAX_PIECES = 160;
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
		m_HudKeys.SetText(" Click/Space place   Up/Down kind   Left/Right piece   PgUp/PgDn turn start   N/B go on from selected   Backspace back   Esc end chain ");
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
	protected void DrawMarkers()
	{
		m_Shapes.Clear();
		if (m_aChain.IsEmpty())
			return;

		GZ_DirtWallLink last = m_aChain[m_aChain.Count() - 1];
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		vector lift = Vector(0, 0.15, 0);
		m_Shapes.AddSphere(last.m_vEnd + lift, MARKER_RADIUS, COL_END, flags);
		m_Shapes.AddArrow(last.m_vEnd + lift, last.m_vEnd + lift + Dir(last.m_fHeading) * 0.8, 0, COL_END, flags);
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
		m_iNodeCount = -1;		// the new piece's ends are looked up with the next mouse move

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
			ShowHud("Backspace: no piece in the chain, and no wall piece is selected");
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
		if (!now || now.GetParent())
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
			if (!src || src.GetParent())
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
		WatchSelection();
		ShowGhost();
		ShowHud();
	}

	//------------------------------------------------------------------------------------------------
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
		PlaceHere();
	}

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		FillCatalogue();
		if (m_bHaveMouse)
			WatchSelection();

		if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
		{
			if (!isAutoRepeat)
			{
				if (m_bHaveMouse)
					TraceGround(m_fMouseX, m_fMouseY);

				PlaceHere();
			}

			return;
		}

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
