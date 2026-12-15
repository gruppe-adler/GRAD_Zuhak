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
//! Pieces grown from a piece keep its width. With "Follow the ground" each one is pitched so its far end lands on the terrain.
//!
//! The pieces' geometry (GZ_CanalKit) is that of Docs/blender/irrigation/canal_build.py: +Z along the canal the way the water
//! runs, +X to the right, pivot at the entry. The prefab list is written by canal_install.py.

//! What the kit's pieces are made of
class GZ_CanalKit
{
	static const int STRAIGHT = 0;
	static const int CURVE_FIRST = 1;	// 5L, 5R, 10L, 10R, 15L, 15R
	static const int CURVE_LAST = 6;
	static const int OUTLET_L = 7;
	static const int OUTLET_R = 8;
	static const int TEE = 9;
	static const int START = 10;
	static const int END = 11;
	static const int BRIDGE = 12;
	static const int COUNT = 13;
	static const int WIDTHS = 3;
	static const string FOLDER = "Structures/Irrigation/Canal/GZ_Canal_";

	//------------------------------------------------------------------------------------------------
	static string NameOf(int kind)
	{
		array<string> names = {"Straight_1", "Curve_5_L", "Curve_5_R", "Curve_10_L", "Curve_10_R", "Curve_15_L", "Curve_15_R", "Outlet_L", "Outlet_R", "T", "Start", "End", "Bridge_1"};
		return names[kind];
	}

	//------------------------------------------------------------------------------------------------
	static string WidthName(int width)
	{
		array<string> names = {"0.15 m", "0.25 m", "0.35 m"};
		return names[width];
	}

	//------------------------------------------------------------------------------------------------
	//! width * COUNT + kind of a prefab of the kit, -1 for anything else
	static int CodeOf(string path)
	{
		string folder = FOLDER;
		string widths = "SML";
		int at = path.IndexOf(folder);
		if (at < 0 || !path.EndsWith(".et"))
			return -1;

		int from = at + folder.Length();
		int width = widths.IndexOf(path.Substring(from, 1));
		if (width < 0)
			return -1;

		string name = path.Substring(from + 2, path.Length() - from - 5);
		for (int kind = 0; kind < COUNT; kind++)
		{
			if (NameOf(kind) == name)
				return width * COUNT + kind;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! Degrees a curve turns the way the water runs, right positive
	static float TurnOf(int kind)
	{
		if (kind < CURVE_FIRST || kind > CURVE_LAST)
			return 0;

		int step = (kind - CURVE_FIRST) / 2 + 1;
		float degrees = step * 5;
		if ((kind - CURVE_FIRST) % 2 == 0)
			return -degrees;

		return degrees;
	}

	//------------------------------------------------------------------------------------------------
	static int PortCount(int kind)
	{
		if (kind == TEE)
			return 3;

		if (kind == START || kind == END)
			return 1;

		return 2;
	}

	//------------------------------------------------------------------------------------------------
	//! Where an end of the piece is, from its pivot
	static vector PortPos(int kind, int width, int port)
	{
		if (kind == TEE)
		{
			if (port == 1)
				return "0 0 2";

			if (port == 2)
				return Vector(0.95 + 0.05 * width, 0, 1);

			return vector.Zero;
		}

		if (kind == START)
			return "0 0 1.2";

		if (port == 0)
			return vector.Zero;

		return GZ_CanalPath.Chord(TurnOf(kind));
	}

	//------------------------------------------------------------------------------------------------
	//! Heading out of the piece at that end, degrees
	static float PortYaw(int kind, int port)
	{
		if (kind == START)
			return 0;

		if (port == 0)
			return 180;

		if (kind == TEE)
		{
			if (port == 2)
				return 90;

			return 0;
		}

		return TurnOf(kind);
	}

	//------------------------------------------------------------------------------------------------
	//! Does the water leave the piece there?
	static bool IsExit(int kind, int port)
	{
		return kind == START || port > 0;
	}

	//------------------------------------------------------------------------------------------------
	//! The point the slope is measured to when joined by this end: the far end (a start or an end: its closed head)
	static vector FarPoint(int kind, int width, int port)
	{
		if (kind == START)
			return vector.Zero;

		if (kind == END)
			return "0 0 1.2";

		vector from = PortPos(kind, width, port);
		vector best = from;
		for (int p = 0; p < PortCount(kind); p++)
		{
			vector at = PortPos(kind, width, p);
			if (Math.AbsFloat(at[2] - from[2]) > Math.AbsFloat(best[2] - from[2]))
				best = at;
		}

		return best;
	}
}

//! A canal piece that stands in the world
class GZ_CanalPiece
{
	IEntitySource m_Src;
	int m_iKind;
	int m_iWidth;
}

//! One end of a piece in the world, with where it is right now
class GZ_CanalPort
{
	int m_iWorld;		// index in the tool's piece list
	int m_iPort;
	int m_iWidth;
	bool m_bExit;
	vector m_vPos;
	vector m_vDir;		// out of the piece, flat
}

//! One piece offered at an open end
class GZ_CanalEntry
{
	int m_iGroup;
	int m_iKind;
	int m_iPort;		// the end it is joined by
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
	protected static const int GROUP_END = 4;
	protected static const int GROUP_START = 5;
	protected static const int GROUP_COUNT = 6;

	protected static const int COL_HOVER = 0xFFFFFF00;
	protected static const int COL_PICK = 0xFF00FFFF;
	protected static const int COL_OPEN_IN = 0xCCFF2020;
	protected static const int COL_OPEN_OUT = 0xCC3080FF;
	protected static const int COL_GHOST = 0xFFFF55FF;
	protected static const float OCCUPIED_WITHIN = 0.25;
	protected static const float MARKER_LIFT = 0.1;
	protected static const float DRAG_PIXELS = 12;
	protected static const int HOVER_INTERVAL_MS = 30;
	protected static const int REFRESH_INTERVAL_MS = 1500;
	protected static const int MARKERS_MAX = 400;
	protected static const ResourceName GHOST_MATERIAL = "{5E7A9C31D04B82F6}Assets/Tunnels/TT/Data/TT_GhostPreview.emat";
	protected static const float STRIP_X = 20;
	protected static const float STRIP_Y = 88;
	protected static const float STRIP_ROW_H = 19;
	protected static const float STRIP_TEXT = 12;
	protected static const float STRIP_CHAR_W = 7.4;

	protected ref array<ResourceName> m_aPrefabs = {};
	protected ref array<ref GZ_CanalPiece> m_aWorld = {};
	protected ref array<ref GZ_CanalPort> m_aAll = {};
	protected ref array<ref GZ_CanalPort> m_aOpen = {};
	protected ref array<IEntitySource> m_aWater = {};	// the polylines of the canal's rivers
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
		m_fPathGap = tool.m_fCanalPathGap;
		m_fPathOverlap = tool.m_fCanalPathOverlap;
		m_fPathWedge = tool.m_fCanalPathWedge;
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
	//! width * COUNT + kind of what an entity was made from (also a child prefab of a kit prefab), -1 for anything else
	protected int CodeOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor; depth++)
		{
			string path = ancestor.GetResourceName();
			int code = GZ_CanalKit.CodeOf(path);
			if (code >= 0)
				return code;

			ancestor = ancestor.GetAncestor();
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	protected void RefreshWorld()
	{
		int started = System.GetTickCount();
		m_aWorld.Clear();
		m_aWater.Clear();
		int count = m_API.GetEditorEntityCount();
		m_iEntityCount = count;
		m_iLastRefresh = started;
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src || src.GetParent())
				continue;

			int code = CodeOfSource(src);
			if (code < 0)
			{
				if (src.GetName().StartsWith(GZ_CanalRiver.NAME))
					m_aWater.Insert(src);

				continue;
			}

			GZ_CanalPiece piece = new GZ_CanalPiece();
			piece.m_Src = src;
			piece.m_iKind = code % GZ_CanalKit.COUNT;
			piece.m_iWidth = code / GZ_CanalKit.COUNT;
			m_aWorld.Insert(piece);
		}

		GatherPorts();
	}

	//------------------------------------------------------------------------------------------------
	//! Lays the water again along the canals that pass `at`; call right after RefreshWorld
	protected void Water(notnull array<vector> at, bool everything = false)
	{
		if (!m_bWater && !everything)
			return;

		m_API.BeginEntityAction("Canal: water");
		int laid = GZ_CanalWater.Sync(m_API, m_aWorld, m_aAll, m_aWater, at, everything);
		m_API.EndEntityAction();
		m_iEntityCount = m_API.GetEditorEntityCount();
		Print(string.Format("GZ_CanalTool: %1 river(s) laid", laid));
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
	protected int CellKey(int x, int z)
	{
		return (x * 73856093) ^ (z * 19349663);
	}

	//------------------------------------------------------------------------------------------------
	//! Every end of every piece as the pieces stand now, and which of them are open
	protected void GatherPorts()
	{
		m_aAll.Clear();
		m_aOpen.Clear();
		map<int, ref array<int>> cells = new map<int, ref array<int>>();
		foreach (int w, GZ_CanalPiece piece : m_aWorld)
		{
			IEntity entity = m_API.SourceToEntity(piece.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			for (int p = 0; p < GZ_CanalKit.PortCount(piece.m_iKind); p++)
			{
				vector local = GZ_CanalKit.PortPos(piece.m_iKind, piece.m_iWidth, p);
				vector heading = GZ_TunnelGrower.Rot("0 0 1", GZ_CanalKit.PortYaw(piece.m_iKind, p));
				vector dir = mat[0] * heading[0] + mat[2] * heading[2];
				dir[1] = 0;
				GZ_CanalPort port = new GZ_CanalPort();
				port.m_iWorld = w;
				port.m_iPort = p;
				port.m_iWidth = piece.m_iWidth;
				port.m_bExit = GZ_CanalKit.IsExit(piece.m_iKind, p);
				port.m_vPos = mat[3] + mat[0] * local[0] + mat[1] * local[1] + mat[2] * local[2];
				port.m_vDir = dir.Normalized();

				int cellX = Math.Floor(port.m_vPos[0]);
				int cellZ = Math.Floor(port.m_vPos[2]);
				int key = CellKey(cellX, cellZ);
				array<int> cell;
				if (!cells.Find(key, cell))
				{
					cell = new array<int>();
					cells.Insert(key, cell);
				}

				cell.Insert(m_aAll.Count());
				m_aAll.Insert(port);
			}
		}

		foreach (GZ_CanalPort open : m_aAll)
		{
			if (IsFree(open, cells))
				m_aOpen.Insert(open);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! No end of another piece sits here
	protected bool IsFree(GZ_CanalPort port, map<int, ref array<int>> cells)
	{
		int x = Math.Floor(port.m_vPos[0]);
		int z = Math.Floor(port.m_vPos[2]);
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				array<int> cell;
				if (!cells.Find(CellKey(x + dx, z + dz), cell))
					continue;

				foreach (int i : cell)
				{
					GZ_CanalPort other = m_aAll[i];
					if (other.m_iWorld != port.m_iWorld && vector.Distance(other.m_vPos, port.m_vPos) < OCCUPIED_WITHIN)
						return false;
				}
			}
		}

		return true;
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
		m_API.SetVariableValue(src, null, "angleX", (pitch * m_fPitchSign).ToString());
		m_API.SetVariableValue(src, null, "angleY", (yaw * m_fYawSign).ToString());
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

		for (int t = -3; t <= 3; t++)
		{
			float turn = t * 5;
			int kind = GZ_CanalKit.STRAIGHT;
			if (t != 0)
			{
				float built = turn * way;
				int step = Math.AbsInt(t);
				kind = GZ_CanalKit.CURVE_FIRST + (step - 1) * 2;
				if (built > 0)
					kind++;
			}

			string label = "straight";
			int degrees = Math.AbsInt(t) * 5;
			if (t < 0)
				label = degrees.ToString() + " left";
			else if (t > 0)
				label = degrees.ToString() + " right";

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

		Resource resource = Resource.Load(m_aPrefabs[m_Target.m_iWidth * GZ_CanalKit.COUNT + entry.m_iKind]);
		ArmaReforgerScripted game = GetGame();
		if (!resource || !resource.IsValid() || !game)
			return;

		vector origin, right, up, forward;
		float yaw, pitch;
		PoseAt(entry.m_iKind, m_Target.m_iWidth, entry.m_iPort, m_Target, origin, yaw, pitch);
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
		int width = m_Target.m_iWidth;
		vector heading = m_Target.m_vDir;
		vector joint = m_Target.m_vPos;
		vector origin;
		float yaw, pitch;
		PoseAt(kind, width, entry.m_iPort, m_Target, origin, yaw, pitch);
		CloseMenu();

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
		RefreshWorld();
		Water(EndsOf(src));
		Print(string.Format("GZ_CanalTool: placed %1 (%2), slope %3 deg", GZ_CanalKit.NameOf(kind), GZ_CanalKit.WidthName(width), pitch.ToString(-1, 1)));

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
			if (src && !src.GetParent() && CodeOfSource(src) >= 0)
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
			SetHud("Connect: the two ends have different widths");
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
			AddChip("M", "water for all canals", false);
			AddChip("Esc", "clear", false);
			return;
		}

		NewRow("TYPE");
		AddChip("Up/Down", "type", false);
		array<string> groups = {"Channel", "Outlet", "T junction", "Crossing", "End", "Start"};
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
