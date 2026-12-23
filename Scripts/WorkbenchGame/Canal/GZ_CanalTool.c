#ifdef WORKBENCH
//! Hover tool for the irrigation canal kit (Prefabs/Structures/Irrigation/Canal), the canal's counterpart of
//! "Entrance Snap (hover)".
//!
//! Open ends carry a ball. Click one (or N / B) and the piece that would go there is shown as a ghost: Up / Down picks the
//! type, Left / Right the piece, Space places it and the tool moves on to the new open end. Backspace takes away the
//! piece of the open end being built on, else the selected pieces; their water goes with them (GZ_CanalPieceComponent).
//! Drag from one open end to another (or Shift+Click both) to run straights and curves between them.
//! Shift+Click on bare ground puts down a new start piece, heading away from the camera, in the width chosen with 1 / 2 / 3.
//! The water is a river laid along the pieces (GZ_CanalWater), renewed as the tool changes them; M lays it for every canal.
//! Arrows show which way it runs, coloured by the ground under them: green falls, blue is level, red rises (nothing is
//! moved for you). The ghost carries the same arrow. Point at a canal and press PageUp or PageDown to turn that stretch (up to the next
//! junction or end) round. L shapes the ground from the selected piece on, so the water has nowhere to climb.
//! After sculpting the terrain, tick "Re-seat this canal" on any piece's GZ_CanalPieceComponent (GZ_CanalNet.Reseat).
//! Pieces grown from a piece keep its width; the adapters (type "Adapter") go one width up or down. With "Follow the ground" each one is pitched so its far end lands on the terrain.
//!
//! The pieces' geometry (GZ_CanalKit) is that of Docs/blender/irrigation/canal_build.py: +Z along the canal the way the water
//! runs, +X to the right, pivot at the entry. The prefab list is written by canal_install.py.

//! One piece offered at an open end
class GZ_CanalEntry
{
	int m_iGroup;
	int m_iKind;
	int m_iPort;		// the end it is joined by
	int m_iWidth;		// of the piece itself: an adapter's differs from the open end's when joined by its other end
	float m_fTurn;		// degrees to the far end as seen from the open end, right positive (channel pieces)
	bool m_bAgainst;	// the water of the two pieces would run against each other
	string m_sLabel;
}

class GZ_CanalTool : GZ_KitBase
{
	[Attribute("0.45", UIWidgets.EditBox, "How close, in metres, the cursor has to pass to an open end to pick it", category: "Canal")]
	protected float m_fPickRadius;

	[Attribute("0.07", UIWidgets.EditBox, "Radius of the balls on the open ends, metres", category: "Canal")]
	protected float m_fMarkerRadius;

	[Attribute("1", UIWidgets.CheckBox, "Follow the ground: each piece is pitched so its far end lands on the terrain. Off: pieces stay level", category: "Canal")]
	protected bool m_bFollowGround;

	[Attribute("8", UIWidgets.EditBox, "Steepest slope a piece is pitched to, degrees", category: "Canal")]
	protected float m_fMaxSlope;

	[Attribute("1", UIWidgets.CheckBox, "After placing a piece go on to its open end straight away", category: "Canal")]
	protected bool m_bChain;

	[Attribute("1", UIWidgets.CheckBox, "Lay the water: a river along the pieces of every canal the tool changes. M lays it for all canals at once", category: "Canal")]
	protected bool m_bWater;

	[Attribute("0.5", UIWidgets.EditBox, "Flow arrows: ground that falls or rises less than this, centimetres per metre, counts as level", category: "Canal")]
	protected float m_fLevelWithin;

	[Attribute("1.5", UIWidgets.EditBox, "L, shape the ground: the most any place may be cut or filled, metres. Needs more: nothing is changed", category: "Canal")]
	protected float m_fDeepest;

	[Attribute("0.03", UIWidgets.EditBox, "Connecting two ends: the most one joint of the run may be off, metres", category: "Connect")]
	protected float m_fPathGap;

	[Attribute("0.12", UIWidgets.EditBox, "Connecting two ends: the most one piece of the run may run into the next, metres. Overlaps hide, gaps don't", category: "Connect")]
	protected float m_fPathOverlap;

	[Attribute("1.5", UIWidgets.EditBox, "Connecting two ends: the most one joint of the run may be off, degrees", category: "Connect")]
	protected float m_fPathWedge;

	protected static const int GROUP_CHANNEL = 0;
	protected static const int GROUP_OUTLET = 1;
	protected static const int GROUP_TEE = 2;
	protected static const int GROUP_BRIDGE = 3;
	protected static const int GROUP_ADAPTER = 4;
	protected static const int GROUP_END = 5;
	protected static const int GROUP_START = 6;
	protected static const int GROUP_COUNT = 7;

	protected static const int COL_HOVER = 0xFFFFFF00;
	protected static const int COL_PICK = 0xFF00FFFF;
	protected static const int COL_OPEN_IN = 0xCCFF2020;
	protected static const int COL_OPEN_OUT = 0xCC3080FF;
	protected static const int COL_GHOST = 0xFFFF55FF;
	protected static const int COL_FALLS = 0xFF30E050;
	protected static const int COL_LEVEL = 0xFF3090FF;
	protected static const int COL_RISES = 0xFFFF3030;
	protected static const int WATER_WAIT_MS = 700;			// after placing, the water waits for this long a pause
	protected static const int REDRAW_INTERVAL_MS = 500;	// so sculpting the terrain shows on the arrows
	protected static const float FLOW_WITHIN = 40;		// metres from the camera
	protected static const float OCCUPIED_WITHIN = 0.25;
	protected static const float MARKER_LIFT = 0.1;
	protected static const float DRAG_PIXELS = 12;
	protected static const int HOVER_INTERVAL_MS = 30;
	protected static const int REFRESH_INTERVAL_MS = 1500;
	protected static const int MARKERS_MAX = 400;
	protected static const ResourceName GHOST_MATERIAL = "{5E7A9C31D04B82F6}Assets/Tunnels/TT/Data/TT_GhostPreview.emat";
	protected static const float STRIP_X = 20;
	protected static const float STRIP_Y = 88;
	protected static const float STRIP_ROW_H = 26;	// chip boxes render up to ~21 px tall; 19 made the rows grow into each other
	protected static const float STRIP_TEXT = 12;
	protected static const float STRIP_CHAR_W = 12.0;	// measured in the engine: the debug font advances ~12.3 px/char at size 13 (letter-spaced), not 7.4; 7.4 made every chip overlap the next

	protected ref array<ResourceName> m_aPrefabs = {};
	protected ref array<ref GZ_CanalPiece> m_aWorld = {};
	protected ref array<ref GZ_CanalPort> m_aAll = {};
	protected ref array<ref GZ_CanalPort> m_aOpen = {};
	protected ref array<IEntitySource> m_aWater = {};	// the polylines of the canal's rivers
	protected ref array<vector> m_aUnlaid = {};			// places where pieces were added and the water has not followed yet
	protected int m_iUnlaidSince;						// when the last of them was added
	protected int m_iEntityCount = -1;
	protected int m_iLastRefresh;
	protected int m_iLastHover;
	protected int m_iHover = -1;		// index in m_aOpen
	protected string m_sHoverKey;

	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_Hud;
	protected ref array<ref DebugTextScreenSpace> m_aRows = {};
	protected float m_fChipX;
	protected float m_fChipY;
	protected float m_fChipLimit;

	// the open end a piece is being chosen for
	protected bool m_bMenuOpen;
	protected ref GZ_CanalPort m_Target;
	protected ref array<ref GZ_CanalEntry> m_aEntries = {};
	protected int m_iEntry;
	protected IEntity m_Ghost;
	protected int m_iLastGroup;
	protected float m_fLastTurn;
	protected vector m_vLastEnd;
	protected bool m_bCycling;
	protected vector m_vCycleAnchor;
	protected int m_iEndCycle;

	protected int m_iWidth = 1;			// of a new start piece
	protected float m_fMouseX;
	protected float m_fMouseY;
	protected int m_iLastDraw;
	protected float m_fYawSign = 1;		// which way the editor turns / tips an entity; read back after placing
	protected float m_fPitchSign = 1;

	// connecting two ends
	protected bool m_bPathStart;
	protected vector m_vPathStart;
	protected bool m_bPressed;
	protected bool m_bDragging;
	protected vector m_vDragFrom;
	protected float m_fDragX;
	protected float m_fDragY;

	//------------------------------------------------------------------------------------------------
	//! The settings live in the GZ tool: copy them over (a kit made by hand gets no attribute defaults)
	void Take(GZ_Tool tool)
	{
		m_fPickRadius = tool.m_fCanalPickRadius;
		m_fMarkerRadius = tool.m_fCanalMarkerRadius;
		m_bFollowGround = tool.m_bCanalFollowGround;
		m_fMaxSlope = tool.m_fCanalMaxSlope;
		m_bChain = tool.m_bCanalChain;
		m_bWater = tool.m_bCanalWater;
		m_fLevelWithin = tool.m_fCanalLevelWithin;
		m_fDeepest = tool.m_fCanalDeepestCut;
		m_fPathGap = tool.m_fCanalPathGap;
		m_fPathOverlap = tool.m_fCanalPathOverlap;
		m_fPathWedge = tool.m_fCanalPathWedge;
		GZ_CanalNet.s_fMaxSlope = m_fMaxSlope;		// for the re-seat boxes on the pieces
		GZ_CanalNet.s_bWater = m_bWater;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_CanalTool()
	{
		DeleteGhost();
		m_aRows.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		// nothing that needs the world here: after a script reload the tool is activated before its world exists
		m_Hud = null;
		m_iHover = -1;
		m_sHoverKey = "";
		m_iEntityCount = -1;
		m_iLastRefresh = 0;
		m_bPathStart = false;
		m_bPressed = false;
		m_bDragging = false;
		m_bMenuOpen = false;
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		GZ_TunnelPlayHook.s_OnPlay.Insert(HideForPlay);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		CloseMenu();
		m_Shapes.Clear();
		m_aRows.Clear();
		m_Hud = null;
		m_aAll.Clear();
		m_aOpen.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		CloseMenu();
		m_Shapes.Clear();
		m_aRows.Clear();
		m_Hud = null;
		m_aWorld.Clear();
		m_aAll.Clear();
		m_aOpen.Clear();
		m_aWater.Clear();
		m_aUnlaid.Clear();
		m_iEntityCount = -1;
		m_iHover = -1;
		m_sHoverKey = "";
		m_bPathStart = false;
		m_bPressed = false;
		m_bDragging = false;
	}

	//------------------------------------------------------------------------------------------------
	//! Play is starting: nothing the tool draws belongs in the game's picture
	protected void HideForPlay()
	{
		OnBeforeUnloadWorld();
	}

	//------------------------------------------------------------------------------------------------
	override void OnLeaveEvent()
	{
		m_iHover = -1;
		m_sHoverKey = "";
		Redraw();
	}

	//================================================================================================
	// The world
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected bool EnsureHud()
	{
		if (m_Hud)
			return true;

		if (!m_API || !m_API.GetWorld())
			return false;

		m_Hud = DebugTextScreenSpace.Create(m_API.GetWorld(), "", DebugTextFlags.FACE_CAMERA, 20, 62, 13, 0xFFFFFFFF, 0xE61B1F27);
		return m_Hud != null;
	}

	//------------------------------------------------------------------------------------------------
	protected void SetHud(string text)
	{
		if (EnsureHud())
			m_Hud.SetText(" " + text + " ");
	}

	//------------------------------------------------------------------------------------------------
	protected void RefreshWorld()
	{
		int started = System.GetTickCount();
		m_iEntityCount = m_API.GetEditorEntityCount();
		m_iLastRefresh = started;
		GZ_CanalNet.Pieces(m_API, m_aWorld, m_aWater);
		GatherPorts();
	}

	//------------------------------------------------------------------------------------------------
	//! Lays the water again along the canals that pass `at`; call right after RefreshWorld
	protected void Water(notnull array<vector> at, bool everything = false)
	{
		if (!m_bWater && !everything)
		{
			m_aUnlaid.Clear();
			return;
		}

		array<vector> where = {};
		foreach (vector asked : at)
		{
			where.Insert(asked);
		}

		foreach (vector waiting : m_aUnlaid)
		{
			where.Insert(waiting);
		}

		m_aUnlaid.Clear();
		int started = System.GetTickCount();
		m_API.BeginEntityAction("Canal: water");
		int laid = GZ_CanalWater.Sync(m_API, m_aWorld, m_aAll, m_aWater, where, everything);
		m_API.EndEntityAction();
		m_iEntityCount = m_API.GetEditorEntityCount();
		Print(string.Format("GZ_CanalTool: %1 river(s) laid in %2 ms", laid, System.GetTickCount() - started));
	}

	//------------------------------------------------------------------------------------------------
	//! Lays the water that placing left for later: once there has been a pause, or at once (`now`)
	void LayWaiting(bool now)
	{
		if (m_aUnlaid.IsEmpty() || (!now && System.GetTickCount() - m_iUnlaidSince < WATER_WAIT_MS))
			return;

		RefreshWorld();
		array<vector> nothingElse = {};
		Water(nothingElse);
	}

	//------------------------------------------------------------------------------------------------
	//! A piece the tool has just made joins the list, without going through every entity of the world again
	protected void AddToWorld(IEntitySource src, int kind, int width)
	{
		GZ_CanalPiece piece = new GZ_CanalPiece();
		piece.m_Src = src;
		piece.m_iKind = kind;
		piece.m_iWidth = width;
		m_aWorld.Insert(piece);
		m_iEntityCount = m_API.GetEditorEntityCount();
		m_iLastRefresh = System.GetTickCount();
		GatherPorts();
	}

	//------------------------------------------------------------------------------------------------
	//! Where the ends of a piece are
	protected array<vector> EndsOf(IEntitySource src)
	{
		array<vector> ends = {};
		foreach (GZ_CanalPort port : m_aAll)
		{
			if (m_aWorld[port.m_iWorld].m_Src == src)
				ends.Insert(port.m_vPos);
		}

		return ends;
	}

	//------------------------------------------------------------------------------------------------
	//! Every end of every piece as the pieces stand now, and which of them are open
	protected void GatherPorts()
	{
		GZ_CanalNet.Ports(m_API, m_aWorld, m_aAll, m_aOpen);
	}

	//------------------------------------------------------------------------------------------------
	//! The open end at a place (they are remembered by place: the lists are rebuilt all the time)
	protected GZ_CanalPort OpenAt(vector pos)
	{
		foreach (GZ_CanalPort port : m_aOpen)
		{
			if (vector.Distance(port.m_vPos, pos) < OCCUPIED_WITHIN)
				return port;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	protected float Ground(vector at, float fallback)
	{
		float height;
		if (m_API.TryGetTerrainSurfaceY(at[0], at[2], height))
			return height;

		return fallback;
	}

	//================================================================================================
	// Poses
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! The axes of a piece at a heading and a pitch (positive: nose up)
	protected void Axes(float yaw, float pitch, out vector right, out vector up, out vector forward)
	{
		float y = yaw * Math.DEG2RAD;
		float p = pitch * Math.DEG2RAD;
		right = Vector(Math.Cos(y), 0, -Math.Sin(y));
		up = Vector(-Math.Sin(y) * Math.Sin(p), Math.Cos(p), -Math.Cos(y) * Math.Sin(p));
		forward = Vector(Math.Sin(y) * Math.Cos(p), Math.Sin(p), Math.Cos(y) * Math.Cos(p));
	}

	//------------------------------------------------------------------------------------------------
	protected float SlopeFor(float rise, float run)
	{
		float steepest = Math.Sin(m_fMaxSlope * Math.DEG2RAD);
		return Math.Asin(Math.Clamp(rise / run, -steepest, steepest)) * Math.RAD2DEG;
	}

	//------------------------------------------------------------------------------------------------
	//! Where a piece goes so that its end `port` meets an open end
	protected void PoseAt(int kind, int width, int port, GZ_CanalPort target, out vector origin, out float yaw, out float pitch)
	{
		yaw = GZ_TunnelConnect.Wrap(GZ_TunnelGrower.YawOf(-target.m_vDir) - GZ_CanalKit.PortYaw(kind, port));
		vector local = GZ_CanalKit.PortPos(kind, width, port);
		pitch = 0;
		if (m_bFollowGround)
		{
			vector far = GZ_CanalKit.FarPoint(kind, width, port);
			float run = far[2] - local[2];
			if (Math.AbsFloat(run) >= 0.5)
			{
				vector farAt = target.m_vPos + GZ_TunnelGrower.Rot(far - local, yaw);
				pitch = SlopeFor(Ground(farAt, target.m_vPos[1]) - target.m_vPos[1], run);
			}
		}

		vector right, up, forward;
		Axes(yaw, pitch, right, up, forward);
		origin = target.m_vPos - (right * local[0] + up * local[1] + forward * local[2]);
	}

	//------------------------------------------------------------------------------------------------
	//! Create a piece (inside an entity action the caller has begun)
	protected IEntitySource Create(int kind, int width, vector origin, float yaw, float pitch)
	{
		ResourceName prefab = m_aPrefabs[width * GZ_CanalKit.COUNT + kind];
		IEntitySource src = m_API.CreateEntity(prefab, "", m_API.GetCurrentEntityLayerId(), null, origin, Vector(pitch * m_fPitchSign, yaw * m_fYawSign, 0));
		if (!src)
			Print("GZ_CanalTool: CreateEntity failed for " + prefab, LogLevel.WARNING);

		return src;
	}

	//------------------------------------------------------------------------------------------------
	//! Read a placed piece back: if it is turned or tipped the other way round, say so (the caller redoes it)
	protected bool CheckSigns(IEntitySource src, float yaw, float pitch)
	{
		IEntity entity = m_API.SourceToEntity(src);
		if (!entity)
			return false;

		vector mat[4];
		entity.GetWorldTransform(mat);
		vector got = mat[2].Normalized();
		bool changed = false;
		float actual = GZ_TunnelGrower.YawOf(got);
		if (Math.AbsFloat(GZ_TunnelConnect.Wrap(actual - yaw)) > 1 && Math.AbsFloat(GZ_TunnelConnect.Wrap(actual + yaw)) < 1)
		{
			m_fYawSign = -m_fYawSign;
			changed = true;
		}

		if (Math.AbsFloat(pitch) > 0.3 && got[1] * pitch < 0)
		{
			m_fPitchSign = -m_fPitchSign;
			changed = true;
		}

		if (changed)
			Print(string.Format("GZ_CanalTool: the editor turns the other way round (yaw sign %1, pitch sign %2): redoing", m_fYawSign, m_fPitchSign));

		return changed;
	}

	//------------------------------------------------------------------------------------------------
	protected void ApplyPose(IEntitySource src, vector origin, float yaw, float pitch)
	{
		m_API.SetVariableValue(src, null, "coords", origin.ToString(false));
		vector angles = Vector(pitch * m_fPitchSign, yaw * m_fYawSign, 0);
		m_API.SetVariableValue(src, null, "angles", angles.ToString(false));
	}

	//================================================================================================
	// Choosing a piece
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected GZ_CanalEntry AddEntry(int group, int kind, int port, string label)
	{
		GZ_CanalEntry entry = new GZ_CanalEntry();
		entry.m_iGroup = group;
		entry.m_iKind = kind;
		entry.m_iPort = port;
		entry.m_iWidth = m_Target.m_iWidth - GZ_CanalKit.WidthStep(kind, port);
		entry.m_bAgainst = GZ_CanalKit.IsExit(kind, port) == m_Target.m_bExit;
		entry.m_sLabel = label;
		m_aEntries.Insert(entry);
		return entry;
	}

	//------------------------------------------------------------------------------------------------
	//! What fits the open end, in the order the strip shows it. "Left" and "right" are as seen walking away from the end
	protected void BuildEntries()
	{
		m_aEntries.Clear();
		// the end a two-ended piece is joined by so the water carries on: its entry after an exit, its exit before an entry
		int flow = 1;
		if (m_Target.m_bExit)
			flow = 0;

		// channel: sharpest left ... straight ... sharpest right. Walking upstream, a curve turns the other way round
		float way = 1;
		if (flow == 1)
			way = -1;

		array<int> turns = {-30, -15, -10, -5, 0, 5, 10, 15, 30};
		foreach (int degrees : turns)
		{
			float turn = degrees;
			// the curve as built: walking upstream it turns the other way
			float built = turn * way;
			int size = Math.AbsInt(degrees);
			int kind = GZ_CanalKit.STRAIGHT;
			if (size == 30)
			{
				kind = GZ_CanalKit.CURVE_30_L;
				if (built > 0)
					kind = GZ_CanalKit.CURVE_30_R;
			}
			else if (size != 0)
			{
				kind = GZ_CanalKit.CURVE_FIRST + (size / 5 - 1) * 2;
				if (built > 0)
					kind++;
			}

			string label = "straight";
			if (degrees < 0)
				label = size.ToString() + " left";
			else if (degrees > 0)
				label = size.ToString() + " right";

			GZ_CanalEntry channel = AddEntry(GROUP_CHANNEL, kind, flow, label);
			channel.m_fTurn = turn;
		}

		int outletLeft = GZ_CanalKit.OUTLET_L;
		int outletRight = GZ_CanalKit.OUTLET_R;
		if (flow == 1)
		{
			outletLeft = GZ_CanalKit.OUTLET_R;
			outletRight = GZ_CanalKit.OUTLET_L;
		}

		AddEntry(GROUP_OUTLET, outletLeft, flow, "water out left");
		AddEntry(GROUP_OUTLET, outletRight, flow, "water out right");

		AddEntry(GROUP_TEE, GZ_CanalKit.TEE, 1, "branch left");
		AddEntry(GROUP_TEE, GZ_CanalKit.TEE, 2, "splits both ways");
		AddEntry(GROUP_TEE, GZ_CanalKit.TEE, 0, "branch right");

		AddEntry(GROUP_BRIDGE, GZ_CanalKit.BRIDGE, flow, "crossing");
		AddEntry(GROUP_BRIDGE, GZ_CanalKit.BRIDGE, 1 - flow, "crossing, other face first");

		AddEntry(GROUP_BRIDGE, GZ_CanalKit.CAR_BRIDGE, flow, "car crossing");
		AddEntry(GROUP_BRIDGE, GZ_CanalKit.CAR_BRIDGE, 1 - flow, "car crossing, other face first");

		// "narrower" and "wider" as seen walking away from the end. Walking upstream, the other piece does that
		int width = m_Target.m_iWidth;
		if (width > 0)
		{
			int down = GZ_CanalKit.NARROW;
			if (flow == 1)
				down = GZ_CanalKit.WIDEN;

			AddEntry(GROUP_ADAPTER, down, flow, "narrower, to " + GZ_CanalKit.WidthName(width - 1));
		}

		if (width < GZ_CanalKit.WIDTHS - 1)
		{
			int up = GZ_CanalKit.WIDEN;
			if (flow == 1)
				up = GZ_CanalKit.NARROW;

			AddEntry(GROUP_ADAPTER, up, flow, "wider, to " + GZ_CanalKit.WidthName(width + 1));
		}

		AddEntry(GROUP_END, GZ_CanalKit.END, 0, "closed end");
		AddEntry(GROUP_START, GZ_CanalKit.START, 0, "start with pipe");

		foreach (GZ_CanalEntry made : m_aEntries)
		{
			if (made.m_bAgainst)
				made.m_sLabel = made.m_sLabel + " (water runs against it)";
		}
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CanalEntry Selected()
	{
		if (!m_bMenuOpen || m_iEntry < 0 || m_iEntry >= m_aEntries.Count())
			return null;

		return m_aEntries[m_iEntry];
	}

	//------------------------------------------------------------------------------------------------
	//! The first entry of a type: the channel piece of a turn, else the one whose water runs right
	protected int BestOfGroup(int group, float turn)
	{
		int best = -1;
		float bestScore = float.INFINITY;
		foreach (int i, GZ_CanalEntry entry : m_aEntries)
		{
			if (entry.m_iGroup != group)
				continue;

			float score = Math.AbsFloat(entry.m_fTurn - turn);
			if (entry.m_bAgainst)
				score += 1000;

			if (group == GROUP_TEE && entry.m_iPort == 0)
				score -= 1;

			if (score < bestScore)
			{
				best = i;
				bestScore = score;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	protected void OpenMenu(GZ_CanalPort target)
	{
		CloseMenu();
		m_bPathStart = false;
		m_Target = target;
		m_vLastEnd = target.m_vPos;
		BuildEntries();
		m_bMenuOpen = true;
		float turn = 0;
		int group = GROUP_CHANNEL;
		if (m_iLastGroup == GROUP_CHANNEL)
			turn = m_fLastTurn;

		m_iEntry = BestOfGroup(group, turn);
		m_iHover = -1;
		m_sHoverKey = "";
		ShowGhost();
		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	protected void CloseMenu()
	{
		m_bMenuOpen = false;
		m_Target = null;
		m_aEntries.Clear();
		DeleteGhost();
	}

	//------------------------------------------------------------------------------------------------
	protected void DeleteGhost()
	{
		if (!m_Ghost)
			return;

		delete m_Ghost;
		m_Ghost = null;
	}

	//------------------------------------------------------------------------------------------------
	//! The chosen piece as a see-through local entity where it would go
	protected void ShowGhost()
	{
		DeleteGhost();
		GZ_CanalEntry entry = Selected();
		if (!entry)
			return;

		Resource resource = Resource.Load(m_aPrefabs[entry.m_iWidth * GZ_CanalKit.COUNT + entry.m_iKind]);
		ArmaReforgerScripted game = GetGame();
		if (!resource || !resource.IsValid() || !game)
			return;

		vector origin, right, up, forward;
		float yaw, pitch;
		PoseAt(entry.m_iKind, entry.m_iWidth, entry.m_iPort, m_Target, origin, yaw, pitch);
		Axes(yaw, pitch, right, up, forward);
		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		params.Transform[0] = right;
		params.Transform[1] = up;
		params.Transform[2] = forward;
		params.Transform[3] = origin;
		m_Ghost = game.SpawnEntityPrefabLocal(resource, m_API.GetWorld(), params);
		if (m_Ghost)
			SCR_Global.SetMaterial(m_Ghost, GHOST_MATERIAL, true);
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceSelected()
	{
		GZ_CanalEntry entry = Selected();
		if (!entry)
			return;

		int kind = entry.m_iKind;
		int group = entry.m_iGroup;
		float turn = entry.m_fTurn;
		int width = entry.m_iWidth;
		vector heading = m_Target.m_vDir;
		vector joint = m_Target.m_vPos;
		vector origin;
		float yaw, pitch;
		PoseAt(kind, width, entry.m_iPort, m_Target, origin, yaw, pitch);
		CloseMenu();

		int started = System.GetTickCount();
		bool listCurrent = m_API.GetEditorEntityCount() == m_iEntityCount;	// nothing else came or went
		m_API.BeginEntityAction("Canal: add piece");
		IEntitySource src = Create(kind, width, origin, yaw, pitch);
		m_API.EndEntityAction();
		if (!src)
		{
			SetHud("Could not create " + GZ_CanalKit.NameOf(kind));
			return;
		}

		if (CheckSigns(src, yaw, pitch))
		{
			m_API.BeginEntityAction("Canal: add piece (rotation fix)");
			ApplyPose(src, origin, yaw, pitch);
			m_API.EndEntityAction();
		}

		m_API.SetEntitySelection(src);
		m_iLastGroup = group;
		m_fLastTurn = turn;
		m_bCycling = false;
		if (listCurrent)
			AddToWorld(src, kind, width);
		else
			RefreshWorld();

		// the water follows when the placing pauses (LayWaiting): laying it again for every piece is what was slow
		if (m_bWater)
		{
			foreach (vector end : EndsOf(src))
			{
				m_aUnlaid.Insert(end);
			}

			m_iUnlaidSince = System.GetTickCount();
		}

		Print(string.Format("GZ_CanalTool: placed %1 (%2), slope %3 deg, in %4 ms (world searched: %5)", GZ_CanalKit.NameOf(kind), GZ_CanalKit.WidthName(width), pitch.ToString(-1, 1), System.GetTickCount() - started, !listCurrent));

		// carry on from the open end of the new piece that best keeps the heading
		GZ_CanalPort next;
		float nextScore = float.INFINITY;
		foreach (GZ_CanalPort port : m_aOpen)
		{
			if (m_aWorld[port.m_iWorld].m_Src != src)
				continue;

			float score = vector.Distance(port.m_vDir, heading);
			if (score < nextScore)
			{
				next = port;
				nextScore = score;
			}
		}

		if (next && m_bChain)
		{
			OpenMenu(next);
			return;
		}

		m_vLastEnd = joint;
		Redraw();
		ShowHint();
		SetHud("Placed " + GZ_CanalKit.NameOf(kind) + ": N for the next open end");
	}

	//------------------------------------------------------------------------------------------------
	//! A start piece on bare ground, heading away from the camera
	protected void PlaceStart(float x, float y)
	{
		vector traceStart, traceEnd, traceDir;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir))
		{
			SetHud("Shift+click on the ground to put down a start piece");
			return;
		}

		vector camera[4];
		m_API.GetWorld().GetCamera(m_API.GetWorld().GetCurrentCameraId(), camera);
		float yaw = GZ_TunnelGrower.YawOf(camera[2]);
		vector origin = traceEnd;
		origin[1] = Ground(traceEnd, traceEnd[1]);
		float pitch = 0;
		if (m_bFollowGround)
		{
			vector mouth = origin + GZ_TunnelGrower.Rot("0 0 1.2", yaw);
			pitch = SlopeFor(Ground(mouth, origin[1]) - origin[1], 1.2);
		}

		CloseMenu();
		m_API.BeginEntityAction("Canal: new start");
		IEntitySource src = Create(GZ_CanalKit.START, m_iWidth, origin, yaw, pitch);
		m_API.EndEntityAction();
		if (!src)
			return;

		if (CheckSigns(src, yaw, pitch))
		{
			m_API.BeginEntityAction("Canal: new start (rotation fix)");
			ApplyPose(src, origin, yaw, pitch);
			m_API.EndEntityAction();
		}

		m_API.SetEntitySelection(src);
		m_iLastGroup = GROUP_CHANNEL;
		m_fLastTurn = 0;
		RefreshWorld();
		Water(EndsOf(src));
		foreach (GZ_CanalPort port : m_aOpen)
		{
			if (m_aWorld[port.m_iWorld].m_Src == src)
			{
				OpenMenu(port);
				return;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void RemoveSelected()
	{
		array<IEntitySource> doomed = {};
		int selected = m_API.GetSelectedEntitiesCount();
		for (int i = 0; i < selected; i++)
		{
			IEntitySource src = m_API.GetSelectedEntity(i);
			if (src && !src.GetParent() && GZ_CanalNet.CodeOfSource(src) >= 0)
				doomed.Insert(src);
		}

		if (doomed.IsEmpty())
		{
			SetHud("Backspace removes the selected canal pieces: none is selected");
			return;
		}

		Remove(doomed);
	}

	//------------------------------------------------------------------------------------------------
	//! The piece whose open end is being built on: after placing, that is the one just placed
	protected void RemoveNode()
	{
		vector at = m_Target.m_vPos;
		RefreshWorld();
		GZ_CanalPort port = OpenAt(at);
		if (!port)
		{
			SetHud("Remove: there is no piece at this end any more");
			return;
		}

		Remove({m_aWorld[port.m_iWorld].m_Src});
	}

	//------------------------------------------------------------------------------------------------
	//! Deletes pieces (their component takes the water over them away) and opens the end that comes free
	protected void Remove(notnull array<IEntitySource> doomed)
	{
		// where they are joined to the rest: that end comes free again
		RefreshWorld();
		array<vector> joints = {};
		foreach (GZ_CanalPort port : m_aAll)
		{
			if (doomed.Find(m_aWorld[port.m_iWorld].m_Src) >= 0)
				joints.Insert(port.m_vPos);
		}

		CloseMenu();
		m_API.ClearEntitySelection();	// first: the cutting leaves selected water alone
		m_API.BeginEntityAction("Canal: remove");
		foreach (IEntitySource gone : doomed)
		{
			m_API.DeleteEntity(gone);
		}

		m_API.EndEntityAction();
		int removed = doomed.Count();
		RefreshWorld();
		m_bCycling = false;
		m_bPathStart = false;
		foreach (vector joint : joints)
		{
			GZ_CanalPort freed = OpenAt(joint);
			if (freed)
			{
				OpenMenu(freed);
				return;
			}
		}

		Redraw();
		ShowHint();
		SetHud(string.Format("Removed %1 piece(s)", removed));
	}

	//------------------------------------------------------------------------------------------------
	//! N / B: the next / previous open end, nearest first from where the walk began
	protected void JumpEnd(int dir)
	{
		if (m_aOpen.IsEmpty())
		{
			SetHud("No open end in the world: Shift+click the ground for a start piece");
			return;
		}

		if (!m_bCycling)
		{
			m_bCycling = true;
			m_iEndCycle = -1;
			m_vCycleAnchor = m_vLastEnd;
			if (m_vCycleAnchor == vector.Zero)
			{
				vector camera[4];
				m_API.GetWorld().GetCamera(m_API.GetWorld().GetCurrentCameraId(), camera);
				m_vCycleAnchor = camera[3];
			}
		}

		array<GZ_CanalPort> ends = {};
		array<float> distances = {};
		foreach (GZ_CanalPort port : m_aOpen)
		{
			float distance = vector.Distance(port.m_vPos, m_vCycleAnchor);
			int at = ends.Count();
			while (at > 0 && distances[at - 1] > distance)
			{
				at--;
			}

			ends.InsertAt(port, at);
			distances.InsertAt(distance, at);
		}

		int count = ends.Count();
		if (m_iEndCycle < 0 && dir < 0)
			m_iEndCycle = count - 1;
		else
			m_iEndCycle = (m_iEndCycle + dir + count) % count;

		OpenMenu(ends[m_iEndCycle]);
	}

	//================================================================================================
	// Connecting two ends
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void Connect(vector fromPos, vector toPos)
	{
		RefreshWorld();
		GZ_CanalPort from = OpenAt(fromPos);
		GZ_CanalPort to = OpenAt(toPos);
		m_bPathStart = false;
		CloseMenu();
		Redraw();
		if (!from || !to || from == to)
		{
			SetHud("Connect: one of the two ends is gone");
			return;
		}

		if (from.m_iWidth != to.m_iWidth)
		{
			SetHud("Connect: the two ends have different widths. Put an adapter on one of them first");
			return;
		}

		// the run is laid the way the water goes: from the end it leaves to the end it enters
		if (!from.m_bExit && to.m_bExit)
		{
			GZ_CanalPort swap = from;
			from = to;
			to = swap;
		}

		SetHud("Connect: searching...");
		vector p0 = from.m_vPos;
		vector p1 = to.m_vPos;
		p0[1] = 0;
		p1[1] = 0;
		GZ_CanalPath path = new GZ_CanalPath();
		float gap = Math.Max(m_fPathGap, 0.01);
		float wedge = Math.Max(m_fPathWedge, 0.5);
		if (!path.Find(p0, GZ_TunnelGrower.YawOf(from.m_vDir), p1, GZ_TunnelGrower.YawOf(-to.m_vDir), gap, Math.Max(m_fPathOverlap, 0.01), wedge))
		{
			int apart = Math.Round(vector.Distance(p0, p1));
			SetHud(string.Format("Connect: no run found (%1 m apart, at most %2 m, curves of 15 degrees a metre). Ends that are close and askew need more room", apart, GZ_CanalPath.MAX_LENGTH));
			return;
		}

		// heights: along the ground, meeting both ends where they are
		int count = path.m_aTurns.Count();
		float lift0 = from.m_vPos[1] - Ground(from.m_vPos, from.m_vPos[1]);
		float lift1 = to.m_vPos[1] - Ground(to.m_vPos, to.m_vPos[1]);
		array<float> heights = {};
		for (int h = 0; h <= count; h++)
		{
			float share = h;
			share = share / count;
			float level = from.m_vPos[1] + (to.m_vPos[1] - from.m_vPos[1]) * share;
			if (m_bFollowGround)
				level = Ground(path.m_aJoints[h], level) + lift0 + (lift1 - lift0) * share;

			heights.Insert(level);
		}

		// the ground's small bumps would crease the run at its joints: round them off, both ends stay
		for (int pass = 0; pass < 2; pass++)
		{
			float before = heights[0];
			for (int k = 1; k < count; k++)
			{
				float here = heights[k];
				heights[k] = 0.25 * before + 0.5 * here + 0.25 * heights[k + 1];
				before = here;
			}
		}

		array<IEntitySource> made = {};
		array<vector> origins = {};
		array<float> yaws = {};
		array<float> pitches = {};
		m_API.BeginEntityAction("Canal: connect");
		for (int i = 0; i < count; i++)
		{
			float turn = path.m_aTurns[i];
			int kind = GZ_CanalKit.STRAIGHT;
			if (Math.AbsFloat(turn) > 1)
			{
				int step = Math.Round(Math.AbsFloat(turn) / 5);
				kind = GZ_CanalKit.CURVE_FIRST + (step - 1) * 2;
				if (turn > 0)
					kind++;
			}

			vector origin = path.m_aJoints[i];
			origin[1] = heights[i];
			float yaw = GZ_TunnelConnect.Wrap(path.m_aYaws[i]);
			float pitch = SlopeFor(heights[i + 1] - heights[i], path.m_aRuns[i]);
			IEntitySource src = Create(kind, from.m_iWidth, origin, yaw, pitch);
			if (!src)
				continue;

			made.Insert(src);
			origins.Insert(origin);
			yaws.Insert(yaw);
			pitches.Insert(pitch);
		}

		m_API.EndEntityAction();

		// the editor's turning direction, if this session hasn't met it yet: settle it on one piece and redo them all
		foreach (int c, IEntitySource check : made)
		{
			if (CheckSigns(check, yaws[c], pitches[c]))
			{
				m_API.BeginEntityAction("Canal: connect (rotation fix)");
				foreach (int r, IEntitySource redo : made)
				{
					ApplyPose(redo, origins[r], yaws[r], pitches[r]);
				}

				m_API.EndEntityAction();
				break;
			}
		}

		// all of it selected, so Backspace takes it away again
		m_API.ClearEntitySelection();
		foreach (int s, IEntitySource selected : made)
		{
			if (s == 0)
				m_API.SetEntitySelection(selected);
			else
				m_API.AddToEntitySelection(selected);
		}

		RefreshWorld();
		Water({fromPos, toPos});
		Redraw();
		ShowHint();
		float gapCm = path.m_fGap * 100;
		float overlapCm = path.m_fOverlap * 100;
		string result = string.Format("Connected with %1 pieces. Worst joint: off %2 cm, turned %3 deg, overlapping %4 cm. Backspace removes the run", made.Count(), gapCm.ToString(-1, 1), path.m_fWedge.ToString(-1, 1), overlapCm.ToString(-1, 1));
		Print("GZ_CanalTool: " + result);
		SetHud(result);
	}

	//================================================================================================
	// Which way the water runs
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! PageUp / PageDown: the stretch under the cursor, up to the next junction or end, runs the other way from now on
	protected void TurnWater()
	{
		vector traceStart, traceEnd, traceDir;
		bool hit = m_API.TraceWorldPos(m_fMouseX, m_fMouseY, TraceFlags.WORLD | TraceFlags.ENTS, traceStart, traceEnd, traceDir);
		Print(string.Format("GZ_CanalTool: turn water, cursor %1 %2, hit %3 at %4", m_fMouseX, m_fMouseY, hit, traceEnd));
		if (!hit)
		{
			SetHud("Point at a canal and press PageUp/PageDown to turn its water round");
			return;
		}

		CloseMenu();
		RefreshWorld();
		array<vector> nodes = {};
		if (!GZ_CanalWater.Turn(m_API, m_aWorld, m_aAll, traceEnd, nodes))
		{
			Redraw();
			ShowHint();
			SetHud("Point at a canal and press PageUp/PageDown to turn its water round");
			return;
		}

		RefreshWorld();
		Water(nodes);
		Redraw();
		ShowHint();
		SetHud("Water turned round on this stretch");
	}

	//------------------------------------------------------------------------------------------------
	//! L: from the selected piece on, the way the water runs, the ground is shaped so it never climbs
	protected void ShapeGround()
	{
		IEntitySource picked;
		if (m_API.GetSelectedEntitiesCount() > 0)
			picked = m_API.GetSelectedEntity(0);

		while (picked && picked.GetParent())
		{
			picked = picked.GetParent();
		}

		CloseMenu();
		RefreshWorld();
		int at = -1;
		foreach (int w, GZ_CanalPiece piece : m_aWorld)
		{
			if (piece.m_Src == picked)
				at = w;
		}

		Print(string.Format("GZ_CanalTool: shape ground, selected piece %1 of %2", at, m_aWorld.Count()));
		if (at < 0)
		{
			Redraw();
			ShowHint();
			SetHud("Select the canal piece to start from, then press L");
			return;
		}

		GZ_CanalTerrain ground = new GZ_CanalTerrain();
		if (ground.Run(m_API, m_aWorld, m_aAll, at, m_fDeepest))
		{
			m_API.BeginEntityAction("Canal: back on the ground");
			GZ_CanalNet.Reseat(m_API, picked, false, ground.m_aPlanned);
			m_API.EndEntityAction();
			RefreshWorld();
		}

		Redraw();
		ShowHint();
		SetHud(ground.m_sResult);
	}

	//================================================================================================
	// Input
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void UpdateHover(float x, float y)
	{
		int now = System.GetTickCount();
		int entities = m_API.GetEditorEntityCount();
		if (entities < m_iEntityCount || (entities != m_iEntityCount && now - m_iLastRefresh > REFRESH_INTERVAL_MS))
			RefreshWorld();
		else
			GatherPorts();

		vector traceStart, traceEnd, traceDir;
		m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir);
		vector rayEnd = traceStart + traceDir * 2000;
		float reachSq = m_fPickRadius * m_fPickRadius;
		int best = -1;
		float bestScore = float.INFINITY;
		foreach (int i, GZ_CanalPort port : m_aOpen)
		{
			vector marker = port.m_vPos + Vector(0, MARKER_LIFT, 0);
			float raySq = Math3D.PointLineSegmentDistanceSqr(marker, traceStart, rayEnd);
			if (raySq > reachSq)
				continue;

			float score = Math.Sqrt(raySq) + 0.01 * vector.Distance(traceStart, marker);
			if (score < bestScore)
			{
				best = i;
				bestScore = score;
			}
		}

		m_iHover = best;
		string key = "none";
		if (best >= 0)
			key = m_aOpen[best].m_vPos.ToString(false);

		if (key == m_sHoverKey)
			return;

		m_sHoverKey = key;
		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	override void OnMouseMoveEvent(float x, float y)
	{
		m_fMouseX = x;
		m_fMouseY = y;
		if (m_aPrefabs.IsEmpty())
			GZ_CanalPrefabs.Fill(m_aPrefabs);

		if (m_bPressed && !m_bDragging && Math.AbsFloat(x - m_fDragX) + Math.AbsFloat(y - m_fDragY) > DRAG_PIXELS)
		{
			m_bDragging = true;
			m_sHoverKey = "";
		}

		if (!m_Hud && EnsureHud())
		{
			RefreshWorld();
			ShowHint();
		}

		int now = System.GetTickCount();
		if (now - m_iLastHover < HOVER_INTERVAL_MS)
			return;

		m_iLastHover = now;
		UpdateHover(x, y);
		if (now - m_iLastDraw > REDRAW_INTERVAL_MS)
			Redraw();
	}

	//------------------------------------------------------------------------------------------------
	override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		int flags = buttons;
		if ((flags & 1) == 0)
			return;

		if (m_aPrefabs.IsEmpty())
			GZ_CanalPrefabs.Fill(m_aPrefabs);

		RefreshWorld();
		UpdateHover(x, y);
		if (GetModifierKeyState(ModifierKey.SHIFT))
		{
			if (m_iHover < 0)
			{
				PlaceStart(x, y);
				return;
			}

			vector clicked = m_aOpen[m_iHover].m_vPos;
			if (m_bPathStart && vector.Distance(clicked, m_vPathStart) > OCCUPIED_WITHIN)
			{
				Connect(m_vPathStart, clicked);
				return;
			}

			CloseMenu();
			m_bPathStart = true;
			m_vPathStart = clicked;
			Redraw();
			ShowHint();
			SetHud("Connect: Shift+click the end it should lead to (Esc cancels)");
			return;
		}

		m_bPathStart = false;
		m_bCycling = false;
		if (m_iHover >= 0)
		{
			m_bPressed = true;
			m_bDragging = false;
			m_vDragFrom = m_aOpen[m_iHover].m_vPos;
			m_fDragX = x;
			m_fDragY = y;
			OpenMenu(m_aOpen[m_iHover]);
			return;
		}

		// nothing under the cursor: end the choosing and select what is there
		if (m_bMenuOpen)
		{
			CloseMenu();
			Redraw();
			ShowHint();
		}

		m_API.ClearEntitySelection();
		IEntity entity;
		vector traceStart, traceEnd, traceDir;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.ENTS, traceStart, traceEnd, traceDir, entity) || !entity)
			return;

		IEntitySource source = m_API.EntityToSource(entity);
		if (source)
			m_API.SetEntitySelection(source);
	}

	//------------------------------------------------------------------------------------------------
	override void OnMouseReleaseEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		if (!m_bPressed)
			return;

		bool dragged = m_bDragging;
		m_bPressed = false;
		m_bDragging = false;
		if (!dragged)
			return;

		UpdateHover(x, y);
		if (m_iHover >= 0 && vector.Distance(m_aOpen[m_iHover].m_vPos, m_vDragFrom) > OCCUPIED_WITHIN)
			Connect(m_vDragFrom, m_aOpen[m_iHover].m_vPos);
	}

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		if (m_aPrefabs.IsEmpty())
			GZ_CanalPrefabs.Fill(m_aPrefabs);

		if (key == KeyCode.KC_N)
		{
			RefreshWorld();
			JumpEnd(1);
		}
		else if (key == KeyCode.KC_B)
		{
			RefreshWorld();
			JumpEnd(-1);
		}
		else if (key == KeyCode.KC_M)
		{
			CloseMenu();
			RefreshWorld();
			array<vector> nowhere = {};
			Water(nowhere, true);
			Redraw();
			ShowHint();
			SetHud("Water laid along every canal");
		}
		else if (key == KeyCode.KC_PRIOR || key == KeyCode.KC_NEXT)
		{
			if (!isAutoRepeat)
				TurnWater();
		}
		else if (key == KeyCode.KC_L)
		{
			if (!isAutoRepeat)
				ShapeGround();
		}
		else if (key == KeyCode.KC_BACK)
		{
			if (m_bMenuOpen)
				RemoveNode();
			else
				RemoveSelected();
		}
		else if (key == KeyCode.KC_DELETE)
		{
			RemoveSelected();
		}
		else if (key == KeyCode.KC_1 || key == KeyCode.KC_2 || key == KeyCode.KC_3)
		{
			m_iWidth = 0;
			if (key == KeyCode.KC_2)
				m_iWidth = 1;
			else if (key == KeyCode.KC_3)
				m_iWidth = 2;

			ShowHint();
			SetHud("New start pieces: " + GZ_CanalKit.WidthName(m_iWidth) + " of water (Shift+click the ground)");
		}
		else if (key == KeyCode.KC_ESCAPE)
		{
			if (m_bMenuOpen || m_bPathStart)
			{
				m_bPathStart = false;
				CloseMenu();
				Redraw();
				ShowHint();
			}
			else
			{
				m_API.ClearEntitySelection();
			}
		}
		else if (m_bMenuOpen)
		{
			if (key == KeyCode.KC_LEFT)
				Step(-1);
			else if (key == KeyCode.KC_RIGHT)
				Step(1);
			else if (key == KeyCode.KC_UP)
				TypeStep(-1);
			else if (key == KeyCode.KC_DOWN)
				TypeStep(1);
			else if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
				PlaceSelected();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Left / Right: along the pieces of the type
	protected void Step(int dir)
	{
		GZ_CanalEntry current = Selected();
		if (!current)
			return;

		int next = m_iEntry + dir;
		if (next < 0 || next >= m_aEntries.Count() || m_aEntries[next].m_iGroup != current.m_iGroup)
			return;

		m_iEntry = next;
		ShowGhost();
		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	protected void TypeStep(int dir)
	{
		GZ_CanalEntry current = Selected();
		if (!current)
			return;

		int group = (current.m_iGroup + dir + GROUP_COUNT) % GROUP_COUNT;
		int entry = BestOfGroup(group, 0);
		if (entry < 0)
			return;

		m_iEntry = entry;
		ShowGhost();
		Redraw();
		ShowHint();
	}

	//================================================================================================
	// Drawing
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void Redraw()
	{
		m_Shapes.Clear();
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		vector lift = Vector(0, MARKER_LIFT, 0);
		DrawFlow(flags, lift);
		DrawGhostFlow(flags, lift);
		int shown = 0;
		foreach (GZ_CanalPort port : m_aOpen)
		{
			if (shown >= MARKERS_MAX)
				break;

			shown++;
			int colour = COL_OPEN_IN;
			if (port.m_bExit)
				colour = COL_OPEN_OUT;

			m_Shapes.AddSphere(port.m_vPos + lift, m_fMarkerRadius, colour, flags);
		}

		if (m_bMenuOpen)
		{
			m_Shapes.AddSphere(m_Target.m_vPos + lift, m_fMarkerRadius * 1.4, COL_PICK, flags);
			m_Shapes.AddArrow(m_Target.m_vPos + lift, m_Target.m_vPos + lift + m_Target.m_vDir * 0.6, 0, COL_PICK, flags);
		}

		if (m_bPathStart)
			m_Shapes.AddSphere(m_vPathStart + lift, m_fMarkerRadius * 1.6, COL_GHOST, flags);

		if (m_iHover >= 0 && m_iHover < m_aOpen.Count())
		{
			vector over = m_aOpen[m_iHover].m_vPos + lift;
			m_Shapes.AddSphere(over, m_fMarkerRadius * 1.4, COL_HOVER, flags);
			if (m_bDragging)
				m_Shapes.AddLine(m_vDragFrom + lift, over, COL_GHOST, flags);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! An arrow on each metre or so of canal near the camera, pointing the way the water runs, coloured by the ground
	protected void DrawFlow(ShapeFlags flags, vector lift)
	{
		m_iLastDraw = System.GetTickCount();
		if (!m_API.GetWorld() || m_aWorld.IsEmpty())
			return;

		vector camera[4];
		m_API.GetWorld().GetCamera(m_API.GetWorld().GetCurrentCameraId(), camera);
		array<vector> from = {};
		array<vector> to = {};
		GZ_CanalWater.Flow(m_API, m_aWorld, m_aAll, camera[3], FLOW_WITHIN, from, to);
		foreach (int i, vector tail : from)
		{
			if (i >= MARKERS_MAX)
				break;

			m_Shapes.AddArrow(tail + lift, to[i] + lift, 0.1, SlopeColour(tail, to[i]), flags);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! By the terrain from `from` to `to`, the way the water runs: falls, level or rises
	protected int SlopeColour(vector from, vector to)
	{
		float run = vector.DistanceXZ(from, to);
		float rise = Ground(to, to[1]) - Ground(from, from[1]);
		float level = m_fLevelWithin * 0.01 * run;
		if (rise > level)
			return COL_RISES;

		if (rise < -level)
			return COL_FALLS;

		return COL_LEVEL;
	}

	//------------------------------------------------------------------------------------------------
	//! The same arrow for the piece being chosen, over the whole of it
	protected void DrawGhostFlow(ShapeFlags flags, vector lift)
	{
		GZ_CanalEntry entry = Selected();
		if (!entry)
			return;

		vector origin, right, up, forward;
		float yaw, pitch;
		PoseAt(entry.m_iKind, entry.m_iWidth, entry.m_iPort, m_Target, origin, yaw, pitch);
		Axes(yaw, pitch, right, up, forward);
		// from the end it is joined by to its far end; the water goes that way if the open end lets water out
		vector local = GZ_CanalKit.FarPoint(entry.m_iKind, entry.m_iWidth, entry.m_iPort);
		vector far = origin + right * local[0] + up * local[1] + forward * local[2];
		vector from = m_Target.m_vPos;
		vector to = far;
		if (!m_Target.m_bExit)
		{
			from = far;
			to = m_Target.m_vPos;
		}

		vector over = lift * 2;
		m_Shapes.AddArrow(from + over, to + over, 0.2, SlopeColour(from, to), flags);
	}

	//------------------------------------------------------------------------------------------------
	protected float AddText(float x, float y, string text, int colour, int background)
	{
		m_aRows.Insert(DebugTextScreenSpace.Create(m_API.GetWorld(), text, DebugTextFlags.FACE_CAMERA, x, y, STRIP_TEXT, colour, background));
		return text.Length() * STRIP_CHAR_W + 4;
	}

	//------------------------------------------------------------------------------------------------
	protected void NewRow(string label)
	{
		m_fChipX = STRIP_X;
		m_fChipY += STRIP_ROW_H;
		m_fChipX += AddText(m_fChipX, m_fChipY, " " + label + " ", 0xFFFFC857, 0xE61B1F27) + 3;
	}

	//------------------------------------------------------------------------------------------------
	//! A choice (blue when chosen) or, with a key, a keycap and what it does
	protected void AddChip(string key, string text, bool chosen)
	{
		string keyText = "";
		if (!key.IsEmpty())
			keyText = " " + key + " ";

		string padded = " " + text + " ";
		float width = (keyText.Length() + padded.Length()) * STRIP_CHAR_W + 8;
		if (m_fChipX + width > m_fChipLimit && m_fChipX > STRIP_X)
		{
			m_fChipX = STRIP_X;
			m_fChipY += STRIP_ROW_H;
		}

		if (!keyText.IsEmpty())
			m_fChipX += AddText(m_fChipX, m_fChipY, keyText, 0xFFFFFFFF, 0xFF3A4252);

		int background = 0xE62A303B;
		if (chosen)
			background = 0xFF2F6FDE;

		m_fChipX += AddText(m_fChipX, m_fChipY, padded, 0xFFFFFFFF, background) + 3;
	}

	//------------------------------------------------------------------------------------------------
	//! The strip at the top left, redrawn when something changes
	protected void DrawStrip()
	{
		m_aRows.Clear();
		if (!m_API.GetWorld())
			return;

		m_fChipLimit = Math.Max(m_API.GetScreenWidth() - STRIP_X * 2, 500);
		m_fChipY = STRIP_Y - STRIP_ROW_H;
		GZ_CanalEntry current = Selected();
		if (!current)
		{
			NewRow("KEYS");
			AddChip("Click", "an open end", false);
			AddChip("N/B", string.Format("open ends (%1)", m_aOpen.Count()), false);
			AddChip("Drag / Shift+Click two", "connect them", false);
			AddChip("Shift+Click ground", "new start", false);
			AddChip("1/2/3", "width of a new start: " + GZ_CanalKit.WidthName(m_iWidth), false);
			AddChip("Backspace", "remove selected", false);
			AddChip("PgUp/PgDn", "turn the water round", false);
			AddChip("M", "water for all canals", false);
			AddChip("L", "shape ground downstream of the selected piece", false);
			AddChip("Esc", "clear", false);
			return;
		}

		NewRow("TYPE");
		AddChip("Up/Down", "type", false);
		array<string> groups = {"Channel", "Outlet", "T junction", "Crossing", "Adapter", "End", "Start"};
		for (int g = 0; g < GROUP_COUNT; g++)
		{
			AddChip("", groups[g], g == current.m_iGroup);
		}

		NewRow("PIECE");
		AddChip("Left/Right", "piece", false);
		foreach (int i, GZ_CanalEntry entry : m_aEntries)
		{
			if (entry.m_iGroup == current.m_iGroup)
				AddChip("", entry.m_sLabel, i == m_iEntry);
		}

		NewRow("KEYS");
		AddChip("Space", "place", false);
		AddChip("Backspace", "remove this end's piece", false);
		AddChip("N/B", string.Format("other open end (%1)", m_aOpen.Count()), false);
		AddChip("Drag / Shift+Click two", "connect them", false);
		AddChip("PgUp/PgDn", "turn the water round", false);
		AddChip("Esc", "close", false);
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowHint()
	{
		DrawStrip();
		GZ_CanalEntry current = Selected();
		if (current)
			SetHud(string.Format("Canal %1: %2", GZ_CanalKit.WidthName(m_Target.m_iWidth), current.m_sLabel));
		else if (m_iHover >= 0)
			SetHud("Canal: click to place a piece here, drag to another end to connect");
		else
			SetHud("Canal: click an open end or N; Shift+click the ground for a new start");
	}
}
#endif
