#ifdef WORKBENCH
//! Hover tool for joining tunnel and cave pieces by their openings (bones/sockets), with a live preview.
//!
//! Pick the tool in the World Editor tool bar ("Entrance Snap (hover)"). Move the cursor over a piece: its free openings light up
//! (yellow). Click the opening of the piece that is to MOVE (cyan), then point at the free opening it should join: green means
//! it fits (same size, a path with a path, a doorframe with a doorway's room side), red means it doesn't and the HUD line says why.
//! While you hover a fitting opening a ghost box shows where the moving piece will end up. Click: the piece is turned and moved so
//! the two openings meet, position and height equal, facing each other (same maths as the generator, GZ_TunnelGrower.Attach).
//! One undo step per snap. Esc cancels a pick (or clears the selection when nothing is picked).
//!
//! Drag from one free opening onto another (or shift+click both): a random chain of pieces is built between them
//! (GZ_TunnelPathFinder); the two pieces stay where they are. Space: another one.
//!
//! An opening counts as taken when another piece's opening already sits within 0.5 m of it, so pieces that were not selected are
//! known too (unlike the Entrance Snap plugin, which only knows the selection). Pieces are placed yaw-only, like the generator.

//! A catalog piece that stands in the world
class GZ_HoverPiece
{
	IEntitySource m_Src;
	GZ_TunnelCatalog m_Cat;		// the tunnel kit catalog it belongs to
	int m_iPiece;		// index in that catalog
	string m_sName;
}

//! One opening of a piece in the world, with where it is right now
class GZ_HoverSocket
{
	int m_iWorld;		// index in the tool's piece list
	int m_iSocket;		// index in the piece's catalog sockets
	GZ_TunnelSocketDef m_Def;
	vector m_vPos;
	vector m_vDir;
}

//! One piece the menu offers at an opening, and the pose it would get
class GZ_MenuEntry
{
	GZ_TunnelCatalog m_Cat;
	int m_iPiece;
	int m_iSocket;
	vector m_vPos;
	float m_fYaw;
	bool m_bOverlaps;
	string m_sLabel;
	int m_iGroup;		// the generic kind (normal tunnel, dripstone cave, ...)
	int m_iMove;		// 0 walk, 1 crouch, 2 prone: what the passage is after the piece
	int m_iPlaced;		// how many of this piece stand in the world
	bool m_bSteer;		// a two-opening piece: it has a turn and a length
	float m_fTurn;		// degrees, right positive, from the heading it is joined at
	float m_fAhead;		// metres ahead of the joint to its far opening
	float m_fRise;		// metres its far opening lies above the joint, negative below
	int m_iMouth = -1;	// the cave mouthpiece that goes in between (catalog index), -1: none needed
	vector m_vMouthPos;
	float m_fMouthYaw;
}

//! One piece of the catalog that fits the open end, with ALL its sides (the openings it can be joined by, each a pose)
class GZ_Asset
{
	GZ_TunnelCatalog m_Cat;
	int m_iPiece;
	string m_sName;
	int m_iGroup;		// the generic kind (normal tunnel, dripstone cave, ...)
	int m_iMove;		// walk / crouch / prone after its first side
	int m_iPlaced;
	string m_sGlyph;	// ^ straight, > right, < left, <> both, U u-turn, *N N more exits
	ref array<ref GZ_MenuEntry> m_aSides = {};
}

//! Footprint of a piece in the world (a box in plan, with its height range), for the overlap hint in the menu
class GZ_HoverFoot
{
	ref array<vector> m_aCorners = {};
	float m_fY0;
	float m_fY1;
}

class GZ_TunnelSnapTool : GZ_KitBase
{
	[Attribute("2.5", UIWidgets.EditBox, "How close, in metres, the cursor ray has to pass to an opening to pick it", category: "Snap")]
	protected float m_fPickRadius;

	[Attribute("0.35", UIWidgets.EditBox, "Radius of the opening markers, metres", category: "Snap")]
	protected float m_fMarkerRadius;

	[Attribute("1", UIWidgets.CheckBox, "Draw a ghost box of the moving piece where it would end up", category: "Snap")]
	protected bool m_bGhost;

	[Attribute("1", UIWidgets.CheckBox, "After placing a piece, go on to the next open end straight away: the new piece's free opening that keeps the heading best, else the nearest other open end. A corridor grows with one key press per piece", category: "Maze")]
	protected bool m_bChain;

	[Attribute("0", UIWidgets.CheckBox, "Hide the pieces that would overlap a placed piece. Off (default): they stay selectable, with a warning. The test uses boxes in plan and height, so curves and rooms give false alarms; key O switches this", category: "Maze")]
	protected bool m_bHideOverlaps;

	[Attribute("1", UIWidgets.CheckBox, "Mark every free opening in the world with a small orange ball, so the open ends of the maze are easy to find", category: "Maze")]
	protected bool m_bFrontier;

	[Attribute("0.12", UIWidgets.EditBox, "Path between two openings: neither piece moves, what the path misses by is spread over its joints. The most one joint may be off, in metres (the step in height: half of it). Smaller is cleaner and found less often", category: "Path")]
	protected float m_fPathGap;

	[Attribute("6000", UIWidgets.EditBox, "Path: how many partial paths are tried before giving up (three attempts). More finds more, and takes longer", category: "Path")]
	protected int m_iPathNodes;

	[Attribute("1", UIWidgets.CheckBox, "Shift+click path: prefer to stay under the ground between the two ends", category: "Path")]
	protected bool m_bPathUnderground;

	protected bool m_bKarezOnly = true;		// a karez joins only karez (GZ tool setting, user 2026-12-23)

	protected static const float PATH_MAX_SPAN = 120;
	protected static const float PATH_MAX_WEDGE = 1.5;		// degrees one joint may be off
	protected static const float DRAG_PIXELS = 12;			// moved this far with the button down: a drag, not a click
	protected static const int COL_HOVER = 0xFFFFFF00;
	protected static const int COL_PICK = 0xFF00FFFF;
	protected static const int COL_CANDIDATE = 0x8855FF00;
	protected static const int COL_OK = 0xFF55FF55;
	protected static const int COL_BAD = 0xFFFF4040;
	protected static const int COL_GHOST = 0xFFFF55FF;
	protected static const float OCCUPIED_WITHIN = 0.5;
	protected static const int HOVER_INTERVAL_MS = 30;
	protected static const int REFRESH_INTERVAL_MS = 1500;
	protected static const float CANDIDATE_RANGE = 120;
	protected static const ResourceName GHOST_MATERIAL = "{5E7A9C31D04B82F6}Assets/Tunnels/TT/Data/TT_GhostPreview.emat";
	protected static const int COL_FRONTIER = 0xCCFF2020;
	protected static const float STRIP_X = 20;
	protected static const float STRIP_Y = 88;
	protected static const float STRIP_ROW_H = 26;	// chip boxes render up to ~21 px tall; 19 made the rows grow into each other
	protected static const float STRIP_TEXT = 12;
	protected static const float OVERLAP_SHRINK = 0.4;
	protected static const int GROUP_COUNT = 7;

	protected ref array<ref GZ_TunnelCatalog> m_aCatalogs = {};
	protected int m_iCatalogKit = -1;
	protected ref array<string> m_aUnknown = {};	// prefabs of our kit's folder that the catalog doesn't know
	protected string m_sNote;
	protected ref map<string, int> m_Cache = new map<string, int>();	// prefab name -> catalog index (or -1)

	protected ref array<ref GZ_HoverPiece> m_aWorld = {};
	protected ref array<ref GZ_HoverSocket> m_aAll = {};		// every opening of every piece, positions as of the last hover update
	protected ref array<ref GZ_HoverSocket> m_aCandidates = {};	// free openings that fit the picked one
	protected int m_iEntityCount = -1;
	protected int m_iLastRefresh;
	protected int m_iLastHover;

	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_Hud;
	// No m_HudBold any more: the old "fake bold" second copy a hair apart rendered visibly doubled
	// on high-DPI screens (the sub-pixel offset gets scaled up), so every text is drawn once now

	// the picked opening (the piece that will move)
	protected IEntitySource m_PickSrc;
	protected int m_iPickSocket = -1;

	// path between two openings: the first one (shift+click), and what was last built (for "another one")
	protected IEntitySource m_PathStart;
	protected int m_iPathStartSocket = -1;
	protected IEntitySource m_PathFrom;
	protected int m_iPathFromSocket;
	protected IEntitySource m_PathTo;
	protected int m_iPathToSocket;
	protected ref array<IEntitySource> m_aPathMade = {};

	// dragging from an opening
	protected IEntitySource m_DragSrc;
	protected int m_iDragSocket;
	protected float m_fDragX;
	protected float m_fDragY;
	protected bool m_bDragging;

	// the opening under the cursor
	protected int m_iHover = -1;		// index in m_aAll
	protected string m_sHoverKey;		// what was last drawn, so shapes are only rebuilt when it changes
	protected string m_sWhy;			// why the hovered opening doesn't fit ("" = fits or nothing picked)

	protected float m_fYawSign = 1;		// which way the editor turns an entity for a yaw; found out on the first snap
	protected int m_iPressLogged;
	protected int m_iKeysLogged;
	protected bool m_bSignKnown;			// the rotation sign was confirmed by a piece that matched the pose it was given

	// true: placing (an open end gets its piece by keys); false: move a piece that is already placed (click its opening, then the opening it joins)
	protected bool m_bMenuMode = true;

	// the piece being placed at an open end: m_bMenuOpen is true while there is one
	protected bool m_bMenuOpen;
	protected ref array<ref GZ_Asset> m_aAssets = {};
	protected ref array<ref DebugTextScreenSpace> m_aRows = {};
	protected ref array<ref GZ_HoverFoot> m_aFoot = {};
	protected int m_iAsset;
	protected int m_iSide;
	protected int m_iMenuWorld;			// the piece whose opening the menu is for
	protected int m_iMenuSocket;
	protected GZ_TunnelCatalog m_MenuCat;
	protected GZ_TunnelSocketDef m_MenuDef;
	protected vector m_vMenuPos;
	protected vector m_vMenuDir;
	protected IEntity m_Ghost;			// the preview of the entry under the cursor (a local entity, not part of the world's data)
	protected ResourceName m_sGhostPrefab;	// the prefab of m_Ghost, to hand it back to GZ_EditorPark
	protected ref array<ref GZ_HoverSocket> m_aFrontier = {};
	protected string m_sLastAsset;			// the piece placed last, offered first at the next open end
	protected float m_fLastTurn;
	protected int m_iLastMove;
	protected int m_iLastLevel;		// the piece placed last led up (1), down (-1) or neither (0)
	protected bool m_bTypeOpen;				// the other types are shown on the strip (only while navigating with Up / Down)
	protected int m_iTypeOpenTick;
	protected float m_fChipX;				// layout of the key strip
	protected float m_fChipY;
	protected float m_fChipLimit;
	protected int m_iMenuHidden;			// entries left out because they would overlap
	protected vector m_vLastEnd;			// the open end the camera and the list were last at
	protected bool m_bCycling;				// key N is stepping through the open ends round m_vCycleAnchor
	protected vector m_vCycleAnchor;
	protected int m_iEndCycle;
	protected float m_fMouseX;
	protected float m_fMouseY;
	protected bool m_bCalibLogged;

	//------------------------------------------------------------------------------------------------
	//! The settings live in the GZ tool: copy them over (a kit made by hand gets no attribute defaults)
	void Take(GZ_Tool tool)
	{
		m_fPickRadius = tool.m_fTunnelPickRadius;
		m_fMarkerRadius = tool.m_fTunnelMarkerRadius;
		m_bGhost = tool.m_bTunnelGhost;
		m_bChain = tool.m_bTunnelChain;
		m_bHideOverlaps = tool.m_bTunnelHideOverlaps;
		m_bFrontier = tool.m_bTunnelFrontier;
		m_fPathGap = tool.m_fTunnelPathGap;
		m_iPathNodes = tool.m_iTunnelPathNodes;
		m_bPathUnderground = tool.m_bTunnelPathUnderground;
		m_bKarezOnly = tool.m_bTunnelKarezOnly;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_TunnelSnapTool()
	{
		DeleteGhost();
		m_aRows.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		EndDrag();
		ForgetPath();
		m_PickSrc = null;
		m_iPickSocket = -1;
		m_iHover = -1;
		m_sHoverKey = "";
		m_iEntityCount = -1;
		m_iLastRefresh = 0;

		// Nothing that needs the world here: after a script reload the editor activates the tool again before its world exists
		// (creating the text here crashed the Workbench). The text, the catalog and the scan come with the first mouse move.
		m_Hud = null;
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		GZ_TunnelPlayHook.s_OnPlay.Insert(HideForPlay);
	}

	//------------------------------------------------------------------------------------------------
	//! Play is starting: nothing the tool draws belongs in the game's picture. It all comes back with the next mouse move
	protected void HideForPlay()
	{
		OnBeforeUnloadWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	//! The on-screen text line, made when there is a world for it
	protected bool EnsureHud()
	{
		if (m_Hud)
			return true;

		if (!m_API)
			return false;

		BaseWorld world = m_API.GetWorld();
		if (!world)
			return false;

		m_Hud = DebugTextScreenSpace.Create(world, "", DebugTextFlags.FACE_CAMERA, 20, 62, 13, 0xFFFFFFFF, 0xE61B1F27);
		return m_Hud != null;
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		EndDrag();
		ForgetPath();
		CloseMenu();
		m_Shapes.Clear();
		m_Hud = null;
		m_aAll.Clear();
		m_aCandidates.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		EndDrag();
		ForgetPath();
		CloseMenu();
		m_aWorld.Clear();
		m_aAll.Clear();
		m_aCandidates.Clear();
		m_PickSrc = null;
		m_iEntityCount = -1;
	}

	//------------------------------------------------------------------------------------------------
	override void OnLeaveEvent()
	{
		m_iHover = -1;
		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		int flags = buttons;
		m_fMouseX = x;
		m_fMouseY = y;
		if (m_iPressLogged < 3)
		{
			Print("GZ_TunnelSnapTool: mouse press, button flags " + flags.ToString() + " (bit 1 = left button is what picks)");
			m_iPressLogged++;
		}

		if ((flags & 1) == 0)
			return;

		m_iLastHover = 0;
		UpdateHover(x, y);
		if (GetModifierKeyState(ModifierKey.SHIFT))
		{
			if (m_iHover >= 0)
				ShiftClickOpening(m_aAll[m_iHover]);
			else
				SetHud("Path: shift+click a free opening (the balls); Esc cancels");

			return;
		}

		ForgetPath();
		EndDrag();
		if (m_iHover >= 0)
		{
			// a click as ever; held and let go over another opening, it was a drag (see OnMouseReleaseEvent)
			if (m_bMenuMode)
			{
				m_DragSrc = m_aWorld[m_aAll[m_iHover].m_iWorld].m_Src;
				m_iDragSocket = m_aAll[m_iHover].m_iSocket;
				m_fDragX = x;
				m_fDragY = y;
			}

			ClickOpening(m_aAll[m_iHover]);
			return;
		}

		// nothing under the cursor: end the placement or a pick, and select what is there (the default click is replaced while a tool is active)
		if (m_bMenuOpen)
		{
			CloseMenu();
			Redraw();
			ShowHint();
		}

		if (m_PickSrc)
		{
			ClearPick();
			Redraw();
			ShowHint();
		}

		m_API.ClearEntitySelection();
		IEntity entity;
		vector traceStart, traceEnd, traceDir;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.ENTS, traceStart, traceEnd, traceDir, entity))
			return;

		if (!entity)
			return;

		IEntitySource entitySource = m_API.EntityToSource(entity);
		if (entitySource)
			m_API.SetEntitySelection(entitySource);
	}

	//------------------------------------------------------------------------------------------------
	override void OnMouseReleaseEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		if (!m_DragSrc)
			return;

		if (!m_bDragging)
		{
			EndDrag();
			return;
		}

		m_iLastHover = 0;
		UpdateHover(x, y);
		GZ_HoverSocket from = FindSocket(m_DragSrc, m_iDragSocket);
		EndDrag();
		GZ_HoverSocket to;
		if (m_iHover >= 0)
			to = m_aAll[m_iHover];

		if (!from || !to || (from.m_iWorld == to.m_iWorld && from.m_iSocket == to.m_iSocket))
		{
			Redraw();
			ShowHint();
			return;
		}

		StartPath(from, to);
	}

	//------------------------------------------------------------------------------------------------
	protected void EndDrag()
	{
		m_DragSrc = null;
		m_bDragging = false;
	}

	//------------------------------------------------------------------------------------------------
	//! Rebuild a kit's catalog from its prefabs (measures them in the world, like the generator's Rebuild catalog), then rescan
	protected void RebuildKit(int kit)
	{
		ForgetPath();
		CloseMenu();
		ClearPick();
		GZ_TunnelCatalog catalog = new GZ_TunnelCatalog(kit);
		if (!catalog.Get(m_API, true))
		{
			Print("GZ_TunnelSnapTool: rebuilding the catalog of kit " + kit.ToString() + " failed", LogLevel.WARNING);
			return;
		}

		Print(string.Format("GZ_TunnelSnapTool: catalog of kit %1 rebuilt: %2 pieces", kit, catalog.m_aPieces.Count()));
		m_aCatalogs.Clear();
		m_iHover = -1;
		m_sHoverKey = "";
		ClearPick();
		if (LoadCatalog())
			RefreshWorld();

		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	void ButtonRebuildTT()
	{
		RebuildKit(GZ_TunnelCatalog.KIT_TT);
	}

	//------------------------------------------------------------------------------------------------
	//! Which catalog piece a source was made from (also when from a child prefab of one): catalog number * 100000 + index, -1 if none
	int PieceOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		if (!ancestor)
			return -1;

		ResourceName keyName = ancestor.GetResourceName();
		string key = keyName;
		int cached;
		if (!key.IsEmpty() && m_Cache.Find(key, cached))
			return cached;

		int found = -1;
		for (int depth = 0; depth < 6 && ancestor && found < 0; depth++)
		{
			ResourceName ancestorName = ancestor.GetResourceName();
			if (!ancestorName.IsEmpty())
			{
				foreach (int c, GZ_TunnelCatalog catalog : m_aCatalogs)
				{
					int index = catalog.IndexOfPrefab(ancestorName);
					if (index >= 0)
					{
						found = c * 100000 + index;
						break;
					}
				}
			}

			ancestor = ancestor.GetAncestor();
		}

		// one of ours that the catalog has never measured: say so once
		if (found < 0 && !key.IsEmpty())
		{
			string path = GZ_TunnelCatalog.PathOf(keyName);
			bool isTunnelPiece = (path.IndexOf("prefabs/tunnels/pieces/") == 0
				|| path.IndexOf("prefabs/tunnels/rooms/") == 0
				|| path.IndexOf("prefabs/tunnels/entries/") == 0
				|| path.IndexOf("prefabs/tunnels/support/pieces/") == 0
				|| path.IndexOf("prefabs/tunnels/caves/shells/") == 0
				|| path.IndexOf("prefabs/tunnels/caves/links/") == 0
				|| path.IndexOf("prefabs/tunnels/caves/plugs/") == 0
				|| path.IndexOf("prefabs/tunnels/karez/k_") == 0
				|| path.IndexOf("prefabs/tunnels/karez/trans_") == 0);
			if (isTunnelPiece && m_aUnknown.Find(path) < 0)
				m_aUnknown.Insert(path);
		}

		if (!key.IsEmpty())
			m_Cache.Insert(key, found);

		return found;
	}

	//------------------------------------------------------------------------------------------------
	//! Find the catalog pieces among the world's entities (only when the entity count changed, or on activation)
	protected void RefreshWorld()
	{
		int started = System.GetTickCount();
		m_aWorld.Clear();
		int count = m_API.GetEditorEntityCount();
		m_iEntityCount = count;
		m_iLastRefresh = started;
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src || src.GetParent())
				continue;

			int code = PieceOfSource(src);
			if (code < 0)
				continue;

			GZ_HoverPiece piece = new GZ_HoverPiece();
			piece.m_Src = src;
			piece.m_Cat = m_aCatalogs[code / 100000];
			piece.m_iPiece = code % 100000;
			piece.m_sName = src.GetName();
			if (piece.m_sName.IsEmpty())
				piece.m_sName = piece.m_Cat.m_aPieces[piece.m_iPiece].m_sName;

			m_aWorld.Insert(piece);
		}

		GatherSockets();
		if (m_PickSrc)
			RebuildCandidates();

		RebuildFrontier();

		m_sNote = "";
		if (!m_aUnknown.IsEmpty())
		{
			m_sNote = string.Format("  [%1 of our prefabs are not in the catalog, e.g. %2: press Rebuild TT catalog in the tool settings]", m_aUnknown.Count(), m_aUnknown[0]);
			Print("GZ_TunnelSnapTool:" + m_sNote, LogLevel.WARNING);
		}

		Print(string.Format("GZ_TunnelSnapTool: %1 entities scanned, %2 pieces of the catalog, %3 openings, %4 ms", count, m_aWorld.Count(), m_aAll.Count(), System.GetTickCount() - started));
	}

	//------------------------------------------------------------------------------------------------
	//! Every opening of every piece, in world space as the pieces stand now
	protected void GatherSockets()
	{
		m_aAll.Clear();
		foreach (int w, GZ_HoverPiece piece : m_aWorld)
		{
			IEntity entity = m_API.SourceToEntity(piece.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			float yaw = GZ_TunnelGrower.YawOf(mat[2]);
			foreach (int s, GZ_TunnelSocketDef def : piece.m_Cat.m_aPieces[piece.m_iPiece].m_aSockets)
			{
				GZ_HoverSocket socket = new GZ_HoverSocket();
				socket.m_iWorld = w;
				socket.m_iSocket = s;
				socket.m_Def = def;
				socket.m_vPos = mat[3] + GZ_TunnelGrower.Rot(def.m_vPos, yaw);
				socket.m_vDir = GZ_TunnelGrower.Rot(def.m_vDir, yaw);
				m_aAll.Insert(socket);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Is another piece's opening already sitting at this one?
	protected bool IsFree(GZ_HoverSocket socket)
	{
		foreach (GZ_HoverSocket other : m_aAll)
		{
			if (other.m_iWorld == socket.m_iWorld)
				continue;

			if (vector.Distance(other.m_vPos, socket.m_vPos) < OCCUPIED_WITHIN)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! "" if the two openings can be joined, else the reason
	protected string WhyNot(GZ_HoverSocket moverSocket, GZ_HoverSocket targetSocket)
	{
		GZ_TunnelSocketDef mover = moverSocket.m_Def;
		GZ_TunnelSocketDef target = targetSocket.m_Def;
		if (m_aWorld[moverSocket.m_iWorld].m_Cat != m_aWorld[targetSocket.m_iWorld].m_Cat)
			return "different kit";

		// a cave opening is wider than a tunnel's ring: straight on each other they leave an open gap all round
		string moverName = m_aWorld[moverSocket.m_iWorld].m_Cat.m_aPieces[m_aWorld[moverSocket.m_iWorld].m_iPiece].m_sName;
		string targetName = m_aWorld[targetSocket.m_iWorld].m_Cat.m_aPieces[m_aWorld[targetSocket.m_iWorld].m_iPiece].m_sName;
		if (mover.m_iSize == target.m_iSize && IsCaveOpening(moverName, moverSocket.m_iSocket) != IsCaveOpening(targetName, targetSocket.m_iSocket))
			return "a cave opening and a tunnel opening need a mouthpiece (Adapter_Mouth_*) between them";

		return WhyNotDefs(mover, target);
	}

	//------------------------------------------------------------------------------------------------
	protected string WhyNotDefs(GZ_TunnelSocketDef mover, GZ_TunnelSocketDef target)
	{
		if (mover.m_iSize != target.m_iSize)
			return "different size";

		if (mover.m_iRole == GZ_TunnelRole.PATH && target.m_iRole == GZ_TunnelRole.PATH)
			return "";

		if (mover.m_iRole == GZ_TunnelRole.DOOR && target.m_iRole == GZ_TunnelRole.ROOMSIDE)
			return "";

		if (mover.m_iRole == GZ_TunnelRole.ROOMSIDE && target.m_iRole == GZ_TunnelRole.DOOR)
			return "";

		return "a path joins a path, a doorframe joins a doorway's room side";
	}

	//------------------------------------------------------------------------------------------------
	//! The picked opening as it is now (null if the piece is gone)
	protected GZ_HoverSocket PickedSocket()
	{
		if (!m_PickSrc)
			return null;

		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (socket.m_iSocket == m_iPickSocket && m_aWorld[socket.m_iWorld].m_Src == m_PickSrc)
				return socket;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	protected void ClearPick()
	{
		m_PickSrc = null;
		m_iPickSocket = -1;
		m_aCandidates.Clear();
		m_sHoverKey = "";
	}

	//------------------------------------------------------------------------------------------------
	//! Free openings of other pieces that fit the picked one (drawn dim green)
	protected void RebuildCandidates()
	{
		m_aCandidates.Clear();
		GZ_HoverSocket picked = PickedSocket();
		if (!picked)
			return;

		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (socket.m_iWorld == picked.m_iWorld)
				continue;

			if (vector.Distance(socket.m_vPos, picked.m_vPos) > CANDIDATE_RANGE)
				continue;

			if (WhyNot(picked, socket) != "")
				continue;

			if (IsFree(socket))
				m_aCandidates.Insert(socket);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Which free opening is under the cursor (the one the cursor ray passes nearest), and redraw if that changed
	protected void UpdateHover(float x, float y)
	{
		if (m_aCatalogs.IsEmpty() && !LoadCatalog())
			return;

		int now = System.GetTickCount();
		if (m_API.GetEditorEntityCount() != m_iEntityCount && now - m_iLastRefresh > REFRESH_INTERVAL_MS)
			RefreshWorld();
		else
			GatherSockets();

		vector traceStart, traceEnd, traceDir;
		m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir);
		vector rayEnd = traceStart + traceDir * 2000;
		float reachSq = m_fPickRadius * m_fPickRadius;

		GZ_HoverSocket picked = PickedSocket();
		if (m_PickSrc && !picked)
			ClearPick();

		int best = -1;
		float bestScore = float.INFINITY;
		foreach (int i, GZ_HoverSocket socket : m_aAll)
		{
			if (picked && socket.m_iWorld == picked.m_iWorld)
				continue;

			float rayDistSq = Math3D.PointLineSegmentDistanceSqr(socket.m_vPos, traceStart, rayEnd);
			if (rayDistSq > reachSq)
				continue;

			// of two openings the ray passes about equally near, the nearer one to the camera
			float score = Math.Sqrt(rayDistSq) + 0.01 * vector.Distance(traceStart, socket.m_vPos);
			if (score >= bestScore)
				continue;

			if (!IsFree(socket))
				continue;

			best = i;
			bestScore = score;
		}

		m_iHover = best;
		m_sWhy = "";
		string key = "none";
		if (best >= 0)
		{
			GZ_HoverSocket hovered = m_aAll[best];
			if (picked)
				m_sWhy = WhyNot(picked, hovered);

			key = string.Format("%1:%2:%3", hovered.m_iWorld, hovered.m_iSocket, m_sWhy);
		}

		if (key == m_sHoverKey)
			return;

		m_sHoverKey = key;
		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	protected void ClickOpening(GZ_HoverSocket hovered)
	{
		GZ_HoverSocket picked = PickedSocket();
		m_bCycling = false;
		if (!picked && m_bMenuMode)
		{
			OpenMenu(hovered);
			return;
		}

		if (!picked)
		{
			// first click: this is the piece that moves
			m_PickSrc = m_aWorld[hovered.m_iWorld].m_Src;
			m_iPickSocket = hovered.m_iSocket;
			RebuildCandidates();
			m_sHoverKey = "";
			m_iHover = -1;
			Redraw();
			ShowHint();
			return;
		}

		if (m_sWhy != "")
		{
			SetHud("Doesn't fit: " + m_sWhy);
			return;
		}

		Snap(picked, hovered);
		ClearPick();
		GatherSockets();
		RebuildFrontier();
		m_iHover = -1;
		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	protected void Snap(GZ_HoverSocket mover, GZ_HoverSocket target)
	{
		GZ_HoverPiece piece = m_aWorld[mover.m_iWorld];
		vector pos;
		float yaw;
		GZ_TunnelGrower.Attach(target.m_vPos, target.m_vDir, mover.m_Def, pos, yaw);

		m_API.BeginEntityAction("Entrance snap");
		ApplyPose(piece.m_Src, pos, yaw);
		m_API.EndEntityAction();

		CheckYawSign(piece.m_Src, pos, yaw);

		m_API.SetEntitySelection(piece.m_Src);

		// measure what we got
		string result = "";
		IEntity entity = m_API.SourceToEntity(piece.m_Src);
		if (entity)
		{
			vector mat[4];
			entity.GetWorldTransform(mat);
			float actualYaw = GZ_TunnelGrower.YawOf(mat[2]);
			vector now = mat[3] + GZ_TunnelGrower.Rot(mover.m_Def.m_vPos, actualYaw);
			float gapCm = vector.Distance(now, target.m_vPos) * 100;
			float facing = GZ_TunnelGrower.YawOf(GZ_TunnelGrower.Rot(mover.m_Def.m_vDir, actualYaw)) - GZ_TunnelGrower.YawOf(target.m_vDir);
			float facingError = Math.AbsFloat(GZ_TunnelConnect.Wrap(facing - 180));
			result = string.Format("gap %1 cm, facing off by %2 degrees", gapCm.ToString(-1, 1), facingError.ToString(-1, 1));
		}

		string line = string.Format("%1 opening %2 onto %3 opening %4: %5", piece.m_sName, mover.m_iSocket + 1, m_aWorld[target.m_iWorld].m_sName, target.m_iSocket + 1, result);
		Print("GZ_TunnelSnapTool: " + line);
		SetHud("Joined " + line);
	}

	//------------------------------------------------------------------------------------------------
	protected void ApplyPose(IEntitySource src, vector pos, float yaw)
	{
		m_API.SetVariableValue(src, null, "coords", pos.ToString(false));
		m_API.SetVariableValue(src, null, "angleY", (yaw * m_fYawSign).ToString());
	}

	//------------------------------------------------------------------------------------------------
	//! Which way does the editor turn an entity for a yaw? Read it back from the piece just placed. It is only changed when the
	//! piece shows the opposite yaw exactly (a mirror image); a piece that is off for any other reason (a tilted entry, say) says
	//! nothing about the sign. Once a piece has matched, the sign is settled for the session.
	protected void CheckYawSign(IEntitySource src, vector pos, float yaw)
	{
		IEntity entity = m_API.SourceToEntity(src);
		if (!entity)
			return;

		vector mat[4];
		entity.GetWorldTransform(mat);
		float actual = GZ_TunnelGrower.YawOf(mat[2]);
		if (Math.AbsFloat(GZ_TunnelConnect.Wrap(actual - yaw)) <= 2)
		{
			if (Math.AbsFloat(GZ_TunnelConnect.Wrap(yaw)) > 5 && Math.AbsFloat(GZ_TunnelConnect.Wrap(yaw)) < 175)
				m_bSignKnown = true;

			return;
		}

		float turned = Math.AbsFloat(GZ_TunnelConnect.Wrap(yaw));
		if (m_bSignKnown || turned < 5 || turned > 175 || Math.AbsFloat(GZ_TunnelConnect.Wrap(actual + yaw)) > 2)
		{
			Print(string.Format("GZ_TunnelSnapTool: the piece stands at yaw %1, not the %2 asked for (tilted prefab? sign known: %3)", Math.Round(actual), Math.Round(yaw), m_bSignKnown), LogLevel.WARNING);
			return;
		}

		m_fYawSign = -m_fYawSign;
		m_bSignKnown = true;
		Print("GZ_TunnelSnapTool: the editor turns the other way: redoing the rotation with sign " + m_fYawSign.ToString(), LogLevel.WARNING);
		m_API.BeginEntityAction("Entrance snap (rotation fix)");
		ApplyPose(src, pos, yaw);
		m_API.EndEntityAction();
	}

	//================================================================================================
	// Shift+click path
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void ForgetPath()
	{
		m_PathStart = null;
		m_iPathStartSocket = -1;
		m_PathFrom = null;
		m_PathTo = null;
		m_aPathMade.Clear();
	}

	//------------------------------------------------------------------------------------------------
	//! The first shift+click marks an opening, the second builds the path to it
	protected void ShiftClickOpening(GZ_HoverSocket clicked)
	{
		IEntitySource src = m_aWorld[clicked.m_iWorld].m_Src;
		if (!m_PathStart)
		{
			ForgetPath();
			CloseMenu();
			ClearPick();
			m_PathStart = src;
			m_iPathStartSocket = clicked.m_iSocket;
			Redraw();
			ShowHint();
			SetHud(string.Format("Path from %1, opening %2: shift+click the opening it should lead to (Esc cancels)", m_aWorld[clicked.m_iWorld].m_sName, clicked.m_iSocket + 1));
			return;
		}

		if (src == m_PathStart && clicked.m_iSocket == m_iPathStartSocket)
		{
			ForgetPath();
			Redraw();
			ShowHint();
			return;
		}

		GZ_HoverSocket first = FindSocket(m_PathStart, m_iPathStartSocket);
		if (!first)
		{
			ForgetPath();
			SetHud("Path: the first piece is gone, shift+click again");
			return;
		}

		StartPath(first, clicked);
	}

	//------------------------------------------------------------------------------------------------
	//! Both openings chosen (by drag or by two shift+clicks): build between them
	protected void StartPath(GZ_HoverSocket from, GZ_HoverSocket to)
	{
		if (from.m_Def.m_iRole != GZ_TunnelRole.PATH || to.m_Def.m_iRole != GZ_TunnelRole.PATH)
		{
			SetHud("Path: both openings have to be tunnel openings (not doorframes)");
			return;
		}

		IEntitySource fromSrc = m_aWorld[from.m_iWorld].m_Src;
		IEntitySource toSrc = m_aWorld[to.m_iWorld].m_Src;
		int fromSocket = from.m_iSocket;
		int toSocket = to.m_iSocket;
		CloseMenu();
		ClearPick();
		ForgetPath();
		m_PathFrom = fromSrc;
		m_iPathFromSocket = fromSocket;
		m_PathTo = toSrc;
		m_iPathToSocket = toSocket;
		RunPath(false);
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_HoverSocket FindSocket(IEntitySource src, int index)
	{
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (socket.m_iSocket == index && m_aWorld[socket.m_iWorld].m_Src == src)
				return socket;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	//! Which openings have the cave's narrower shape (1.45 x 2.10 m against the dug tunnel's 1.60 x 2.20, measured on the models):
	//! every cave piece's, the cave side of the breakthroughs, the adapter's second
	protected bool IsCaveOpening(string name, int socket)
	{
		if (name.IndexOf("Adapter_Mine") == 0)
			return false;

		if (name.Contains("Adapter"))
			return socket == 1;

		if (name.Contains("Brk_Cutting"))
			return socket == 2;

		if (name.Contains("Brk_"))
			return socket == 1;

		return GZ_TunnelCatalog.ThemeOf(name) == GZ_TunnelTheme.CAVE;
	}

	//------------------------------------------------------------------------------------------------
	//! An adapter with its cave end (second opening) on the opening at pos / dir; pos and dir move on to its dug end
	//! (or of a mine adapter with its mine end on the mine's opening)
	protected GZ_PathStep PlanAdapter(GZ_TunnelPieceDef def, int piece, inout vector pos, inout vector dir)
	{
		GZ_PathStep step = new GZ_PathStep();
		step.m_iPiece = piece;
		step.m_iSocket = 1;
		GZ_TunnelGrower.Attach(pos, dir, def.m_aSockets[1], step.m_vPos, step.m_fYaw);
		pos = step.m_vPos + GZ_TunnelGrower.Rot(def.m_aSockets[0].m_vPos, step.m_fYaw);
		dir = GZ_TunnelGrower.Rot(def.m_aSockets[0].m_vDir, step.m_fYaw);
		return step;
	}

	//------------------------------------------------------------------------------------------------
	//! A cave mouthpiece whose ring has this size (catalog index), -1 if there is none. The seed picks one of them: not every mouth looks the same
	protected int MouthFor(GZ_TunnelCatalog catalog, int size, int seed)
	{
		string family = "Adapter_Mouth_" + GZ_TunnelSize.Name(size) + "_";
		array<int> mouths = {};
		foreach (int p, GZ_TunnelPieceDef def : catalog.m_aPieces)
		{
			if (def.m_sName.IndexOf(family) == 0 && def.m_aSockets.Count() == 2)
				mouths.Insert(p);
		}

		if (mouths.IsEmpty())
			return -1;

		return mouths[seed % mouths.Count()];
	}

	//------------------------------------------------------------------------------------------------
	//! What stands in the world, for the path to keep clear of. skip: the pieces of the path about to be replaced
	protected void AddObstacles(GZ_TunnelPathFinder finder, notnull array<IEntitySource> skip)
	{
		foreach (GZ_HoverPiece piece : m_aWorld)
		{
			if (skip.Find(piece.m_Src) >= 0)
				continue;

			IEntity entity = m_API.SourceToEntity(piece.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			float yaw = GZ_TunnelGrower.YawOf(mat[2]);
			GZ_TunnelPieceDef def = piece.m_Cat.m_aPieces[piece.m_iPiece];
			if (def.m_aSockets.Count() == 2)
			{
				vector a = mat[3] + GZ_TunnelGrower.Rot(def.m_aSockets[0].m_vPos, yaw);
				vector b = mat[3] + GZ_TunnelGrower.Rot(def.m_aSockets[1].m_vPos, yaw);
				array<vector> points = {};
				points.Insert(a);
				GZ_TunnelPathFinder.Along(a, GZ_TunnelGrower.Rot(-def.m_aSockets[0].m_vDir, yaw), b, GZ_TunnelGrower.Rot(def.m_aSockets[1].m_vDir, yaw), points);
				foreach (vector point : points)
				{
					finder.AddObstaclePoint(point);
				}
			}
			else if (def.m_aSockets.Count() == 1)
			{
				// an entry or a dead end: from its opening back into the piece (the incline's stairs climb)
				vector open = mat[3] + GZ_TunnelGrower.Rot(def.m_aSockets[0].m_vPos, yaw);
				vector inward = GZ_TunnelGrower.Rot(-def.m_aSockets[0].m_vDir, yaw);
				float climb = 0;
				if (def.m_sName.Contains("Incline"))
					climb = 0.9;

				int depth = 1;
				if (def.m_iKind == GZ_TunnelKind.ENTRANCE)
					depth = 5;

				for (int d = 0; d < depth; d++)
				{
					float far = d + 0.5;
					finder.AddObstaclePoint(open + inward * far + Vector(0, climb * far, 0));
				}
			}
			else
			{
				finder.AddObstacleBox(def, mat[3], yaw);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Search and build. again: replace the path built last by another one
	protected void RunPath(bool again)
	{
		RefreshWorld();
		if (again)
		{
			// all of it still there? (an undo or a delete takes the offer away)
			foreach (IEntitySource made : m_aPathMade)
			{
				if (!FindSocket(made, 0))
				{
					ForgetPath();
					SetHud("Path: the last one has been changed since, shift+click the two openings again");
					return;
				}
			}
		}

		GZ_HoverSocket from = FindSocket(m_PathFrom, m_iPathFromSocket);
		GZ_HoverSocket to = FindSocket(m_PathTo, m_iPathToSocket);
		if (!from || !to)
		{
			ForgetPath();
			SetHud("Path: one of the two pieces is gone");
			return;
		}

		GZ_TunnelSocketDef toDef = to.m_Def;
		if (KarezApart(from.m_Def, toDef))
		{
			ForgetPath();
			SetHud("Path: a karez only joins a karez (tool settings, Tunnel: karez joins only karez)");
			return;
		}

		GZ_TunnelCatalog catalog = m_aWorld[from.m_iWorld].m_Cat;
		string fromName = catalog.m_aPieces[m_aWorld[from.m_iWorld].m_iPiece].m_sName;
		string toName = catalog.m_aPieces[m_aWorld[to.m_iWorld].m_iPiece].m_sName;

		// a cave opening is narrower than the dug tunnel's: an adapter goes on it, and the path runs from the adapter's other end
		vector startPos = from.m_vPos;
		vector startDir = from.m_vDir;
		vector goal = to.m_vPos;
		vector goalDir = to.m_vDir;
		GZ_PathStep startAdapter;
		GZ_PathStep goalAdapter;
		// the adapter is one of the installed cave mouthpieces (Adapter_Mouth_S_*: standing kit ring on opening "1", the room end on "2"), picked at random
		int adapter = -1;
		array<int> mouths = {};
		foreach (int p, GZ_TunnelPieceDef candidate : catalog.m_aPieces)
		{
			if (candidate.m_sName.IndexOf("Adapter_Mouth_S_") == 0 && candidate.m_aSockets.Count() == 2)
				mouths.Insert(p);
		}

		if (!mouths.IsEmpty())
			adapter = mouths[Math.RandomInt(0, mouths.Count())];

		if (adapter >= 0 && from.m_Def.m_iSize == GZ_TunnelSize.S && IsCaveOpening(fromName, from.m_iSocket))
			startAdapter = PlanAdapter(catalog.m_aPieces[adapter], adapter, startPos, startDir);

		if (adapter >= 0 && toDef.m_iSize == GZ_TunnelSize.S && IsCaveOpening(toName, to.m_iSocket))
			goalAdapter = PlanAdapter(catalog.m_aPieces[adapter], adapter, goal, goalDir);

		// the mine's side branch: its own adapter, and the path runs from that one's tunnel ring
		int fromSize = from.m_Def.m_iSize;
		int toSize = toDef.m_iSize;
		int mineAdapter = -1;
		foreach (int m, GZ_TunnelPieceDef mineDef : catalog.m_aPieces)
		{
			if (mineDef.m_sName == "Adapter_Mine")
				mineAdapter = m;
		}

		if (mineAdapter >= 0 && fromSize == GZ_TunnelSize.M)
		{
			startAdapter = PlanAdapter(catalog.m_aPieces[mineAdapter], mineAdapter, startPos, startDir);
			fromSize = GZ_TunnelSize.S;
		}

		if (mineAdapter >= 0 && toSize == GZ_TunnelSize.M)
		{
			goalAdapter = PlanAdapter(catalog.m_aPieces[mineAdapter], mineAdapter, goal, goalDir);
			toSize = GZ_TunnelSize.S;
		}

		float span = vector.Distance(startPos, goal);
		if (span > PATH_MAX_SPAN)
		{
			ForgetPath();
			SetHud(string.Format("Path: the openings are %1 m apart, the most is %2", Math.Round(span), Math.Round(PATH_MAX_SPAN)));
			return;
		}

		float maxGap = Math.Max(m_fPathGap, 0.02);

		WorldEditorAPI depthApi = null;
		if (m_bPathUnderground)
			depthApi = m_API;

		SetHud("Path: searching...");
		int started = System.GetTickCount();
		GZ_TunnelPathFinder finder = new GZ_TunnelPathFinder(catalog, depthApi, started);
		finder.BuildMoves(fromSize != toSize);
		AddObstacles(finder, m_aPathMade);

		bool found = false;
		for (int attempt = 0; attempt < 3 && !found; attempt++)
		{
			found = finder.Find(startPos, GZ_TunnelGrower.YawOf(startDir), fromSize, goal, GZ_TunnelGrower.YawOf(-goalDir), toSize, maxGap, maxGap * 0.5, PATH_MAX_WEDGE, m_iPathNodes);
		}

		int took = System.GetTickCount() - started;
		if (!found)
		{
			float rise = goal[1] - startPos[1];
			string closest = "none";
			if (finder.m_fNearest < 99999)
				closest = finder.m_fNearest.ToString(-1, 2) + " m";

			string failed = string.Format("Path: none found (%1 m apart, %2 m height difference; closest try %3). Try again, or raise the joint gap in the tool settings (Path); short links have few joints to give", Math.Round(span), rise.ToString(-1, 2), closest);
			Print("GZ_TunnelSnapTool: " + failed, LogLevel.WARNING);
			SetHud(failed);
			return;
		}

		if (startAdapter)
		{
			finder.m_aSteps.InsertAt(startAdapter, 0);
			finder.m_fLength += 3;
		}

		if (goalAdapter)
		{
			finder.m_aSteps.Insert(goalAdapter);
			finder.m_fLength += 3;
		}

		BuildPath(finder, catalog, again);
		Print(string.Format("GZ_TunnelSnapTool: path of %1 pieces from %2 to %3, %4 ms", finder.m_aSteps.Count(), fromName, toName, took));
	}

	//------------------------------------------------------------------------------------------------
	//! Put the found pieces into the world (one undo step); nothing that was there already is touched
	protected void BuildPath(GZ_TunnelPathFinder finder, GZ_TunnelCatalog catalog, bool again)
	{
		CloseMenu();
		m_API.BeginEntityAction("Entrance snap: path");
		if (again)
		{
			foreach (IEntitySource old : m_aPathMade)
			{
				m_API.DeleteEntity(old);
			}
		}

		m_aPathMade.Clear();
		array<vector> positions = {};
		array<float> yaws = {};
		array<string> madeNames = {};
		int layer = m_API.GetCurrentEntityLayerId();
		foreach (GZ_PathStep step : finder.m_aSteps)
		{
			GZ_TunnelPieceDef def = catalog.m_aPieces[step.m_iPiece];
			IEntitySource src = m_API.CreateEntity(def.m_sPrefab, "", layer, null, step.m_vPos, Vector(0, step.m_fYaw * m_fYawSign, 0));
			if (!src)
			{
				Print("GZ_TunnelSnapTool: CreateEntity failed for " + def.m_sPrefab, LogLevel.WARNING);
				continue;
			}

			m_aPathMade.Insert(src);
			madeNames.Insert(def.m_sName);
			positions.Insert(step.m_vPos);
			yaws.Insert(step.m_fYaw);
			WarnKarezCover(def.m_sName, step.m_vPos, step.m_fYaw);
			if (def.m_sName == "K_Shaft")
				ExtendKarezShaftToSurface(step.m_vPos, step.m_fYaw, layer);
		}

		m_API.EndEntityAction();

		// the editor's turning direction, if this session hasn't settled it yet: settle it on one piece, then redo the others
		if (!m_bSignKnown)
		{
			foreach (int c, IEntitySource check : m_aPathMade)
			{
				float turned = Math.AbsFloat(GZ_TunnelConnect.Wrap(yaws[c]));
				if (turned > 5 && turned < 175)
				{
					float sign = m_fYawSign;
					CheckYawSign(check, positions[c], yaws[c]);
					if (sign != m_fYawSign)
					{
						m_API.BeginEntityAction("Entrance snap: path (rotation fix)");
						foreach (int r, IEntitySource redo : m_aPathMade)
						{
							ApplyPose(redo, positions[r], yaws[r]);
						}

						m_API.EndEntityAction();
					}

					break;
				}
			}
		}

		// the whole path selected, so Backspace removes it
		m_API.ClearEntitySelection();
		foreach (int s, IEntitySource selected : m_aPathMade)
		{
			if (s == 0)
				m_API.SetEntitySelection(selected);
			else
				m_API.AddToEntitySelection(selected);
		}

		// powerline wires for cave pieces on the path (links first, so the rooms see them; timbered tunnel
		// corridors before tunnel rooms, 2026-12-21)
		foreach (int pl, IEntitySource madeLink : m_aPathMade)
		{
			if (madeNames[pl].Contains("Cave_Link_") || madeNames[pl].EndsWith("_Sup") || madeNames[pl].EndsWith("_SupL") || madeNames[pl].EndsWith("_SupLamp") || madeNames[pl].EndsWith("_SupLampL"))
				CaveWireHook(madeLink, madeNames[pl]);
		}

		foreach (int pr, IEntitySource madeRoom : m_aPathMade)
		{
			if (madeNames[pr].Contains("Cave_Shell_") || madeNames[pr] == "Room" || madeNames[pr].StartsWith("Room_"))
				CaveWireHook(madeRoom, madeNames[pr]);
		}

		RefreshWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		Redraw();
		DrawMenu();
		float gapCm = finder.m_fGapFlat * 100;
		float stepCm = finder.m_fGapHeight * 100;
		float wedge = Math.AbsFloat(finder.m_fGapYaw);
		string joints = string.Format("each joint off by %1 cm, step %2 cm, %3 deg", gapCm.ToString(-1, 0), stepCm.ToString(-1, 0), wedge.ToString(-1, 1));
		Print("GZ_TunnelSnapTool: " + joints);
		SetHud(string.Format("Path: %1 pieces, %2 m, %3.  Space: another one, X: remove it", m_aPathMade.Count(), Math.Round(finder.m_fLength), joints));
	}

	//------------------------------------------------------------------------------------------------
	//! Cave pieces placed with this tool get their powerline wires like the ones from the cave kit: the cave kit's piece-built hook
	//! (GZ_CaveHook.s_OnPieceBuilt, subscribed by the GZ Cave Wire plugin). kind 0 room, 1 link, 2 plug. Mouthpieces count as links.
	//! Timbered tunnel corridors (<piece>_Sup*, 2026-12-21) count as links, tunnel rooms (Room_*) as rooms.
	protected void CaveWireHook(IEntitySource src, string pieceName)
	{
		if (!src)
			return;

		int kind = -1;
		if (pieceName.Contains("Cave_Shell_") || pieceName == "Room" || pieceName.StartsWith("Room_"))
			kind = 0;
		else if (pieceName.Contains("Cave_Link_") || pieceName.Contains("Adapter_Mouth_") || pieceName.EndsWith("_Sup") || pieceName.EndsWith("_SupL") || pieceName.EndsWith("_SupLamp") || pieceName.EndsWith("_SupLampL"))
			kind = 1;
		else if (pieceName.Contains("Cave_Plug_"))
			kind = 2;

		if (kind < 0)
			return;

		Print(string.Format("GZ_TunnelSnapTool: cave piece %1 built (kind %2): calling the wire hook", pieceName, kind));
		GZ_CaveHook.s_OnPieceBuilt.Invoke(src, pieceName, kind);
	}

	//------------------------------------------------------------------------------------------------
	protected void SetHud(string text)
	{
		if (!EnsureHud())
			return;

		m_Hud.SetText(" " + text + " ");
	}

	//------------------------------------------------------------------------------------------------
	protected void Redraw()
	{
		m_Shapes.Clear();
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		GZ_HoverSocket picked = PickedSocket();
		if (m_bFrontier)
		{
			int shown = 0;
			foreach (GZ_HoverSocket open : m_aFrontier)
			{
				if (shown > 400)
					break;

				shown++;
				m_Shapes.AddSphere(open.m_vPos, m_fMarkerRadius * 0.8, COL_FRONTIER, flags);
			}
		}

		if (m_PathStart)
		{
			foreach (GZ_HoverSocket first : m_aAll)
			{
				if (first.m_iSocket != m_iPathStartSocket || m_aWorld[first.m_iWorld].m_Src != m_PathStart)
					continue;

				m_Shapes.AddSphere(first.m_vPos, m_fMarkerRadius * 1.5, COL_GHOST, flags);
				m_Shapes.AddArrow(first.m_vPos, first.m_vPos + first.m_vDir * 2, 0, COL_GHOST, flags);
			}
		}

		if (m_bDragging)
		{
			GZ_HoverSocket dragged = FindSocket(m_DragSrc, m_iDragSocket);
			if (dragged)
			{
				m_Shapes.AddSphere(dragged.m_vPos, m_fMarkerRadius * 1.5, COL_GHOST, flags);
				if (m_iHover >= 0)
					m_Shapes.AddLine(dragged.m_vPos, m_aAll[m_iHover].m_vPos, COL_GHOST, flags);
			}
		}

		if (m_bMenuOpen)
		{
			m_Shapes.AddSphere(m_vMenuPos, m_fMarkerRadius * 1.3, COL_PICK, flags);
			m_Shapes.AddArrow(m_vMenuPos, m_vMenuPos + m_vMenuDir * 2, 0, COL_PICK, flags);
		}

		if (picked)
		{
			foreach (GZ_HoverSocket candidate : m_aCandidates)
			{
				m_Shapes.AddSphere(candidate.m_vPos, m_fMarkerRadius * 0.7, COL_CANDIDATE, flags);
			}

			m_Shapes.AddSphere(picked.m_vPos, m_fMarkerRadius * 1.3, COL_PICK, flags);
			m_Shapes.AddArrow(picked.m_vPos, picked.m_vPos + picked.m_vDir * 2, 0, COL_PICK, flags);
		}

		if (m_iHover < 0)
			return;

		GZ_HoverSocket hovered = m_aAll[m_iHover];
		int colour = COL_HOVER;
		if (picked)
		{
			colour = COL_OK;
			if (m_sWhy != "")
				colour = COL_BAD;
		}

		m_Shapes.AddSphere(hovered.m_vPos, m_fMarkerRadius * 1.3, colour, flags);
		m_Shapes.AddArrow(hovered.m_vPos, hovered.m_vPos + hovered.m_vDir * 2, 0, colour, flags);
		if (!picked || m_sWhy != "")
			return;

		// the preview: the moving piece where it will stand
		vector pos;
		float yaw;
		GZ_TunnelGrower.Attach(hovered.m_vPos, hovered.m_vDir, picked.m_Def, pos, yaw);
		m_Shapes.AddLine(picked.m_vPos, hovered.m_vPos, COL_GHOST, flags);
		if (!m_bGhost)
			return;

		GZ_HoverPiece pickedPiece = m_aWorld[picked.m_iWorld];
		GZ_TunnelPieceDef def = pickedPiece.m_Cat.m_aPieces[pickedPiece.m_iPiece];
		array<vector> corner = {};
		for (int i = 0; i < 8; i++)
		{
			vector local = Vector(def.m_vMin[0], def.m_vMin[1], def.m_vMin[2]);
			if (i & 1)
				local[0] = def.m_vMax[0];

			if (i & 2)
				local[1] = def.m_vMax[1];

			if (i & 4)
				local[2] = def.m_vMax[2];

			corner.Insert(pos + GZ_TunnelGrower.Rot(local, yaw));
		}

		for (int j = 0; j < 8; j++)
		{
			for (int bit = 1; bit <= 4; bit *= 2)
			{
				if ((j & bit) == 0)
					m_Shapes.AddLine(corner[j], corner[j | bit], COL_GHOST, flags);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Every free opening in the world (drawn as small balls, and what a corridor can still grow from)
	protected void RebuildFrontier()
	{
		m_aFrontier.Clear();
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (IsFree(socket))
				m_aFrontier.Insert(socket);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! One of the two is a karez opening and the other is not: with the setting on, the tool never goes from one to the other
	protected bool KarezApart(GZ_TunnelSocketDef a, GZ_TunnelSocketDef b)
	{
		if (!m_bKarezOnly || !a || !b)
			return false;

		return (a.m_iSize == GZ_TunnelSize.K) != (b.m_iSize == GZ_TunnelSize.K);
	}

	//------------------------------------------------------------------------------------------------
	//! A piece with karez openings and others (Trans_K_C, K_Side_C_*): leads out of the karez into the crouch tunnels
	protected bool IsKarezLink(GZ_TunnelPieceDef def)
	{
		bool karez = false;
		bool other = false;
		foreach (GZ_TunnelSocketDef socket : def.m_aSockets)
		{
			if (socket.m_iSize == GZ_TunnelSize.K)
				karez = true;
			else
				other = true;
		}

		return karez && other;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Fits(GZ_TunnelSocketDef a, GZ_TunnelSocketDef b)
	{
		return WhyNotDefs(a, b) == "";
	}

	//------------------------------------------------------------------------------------------------
	//! Same place and same way up, from either end? (a straight piece, joined by its other opening)
	protected bool SamePlacement(GZ_TunnelPieceDef def, vector posA, float yawA, vector posB, float yawB)
	{
		if (def.m_aSockets.Count() != 2)
			return false;

		vector centre = (def.m_vMin + def.m_vMax) * 0.5;
		vector a = posA + GZ_TunnelGrower.Rot(centre, yawA);
		vector b = posB + GZ_TunnelGrower.Rot(centre, yawB);
		if (vector.Distance(a, b) > 0.25)
			return false;

		float diff = Math.AbsFloat(GZ_TunnelConnect.Wrap(yawA - yawB));
		return diff < 2 || Math.AbsFloat(diff - 180) < 2;
	}

	//------------------------------------------------------------------------------------------------
	//! The box of a piece in plan (four corners, smaller by shrink on every side) and its height range
	protected GZ_HoverFoot Footprint(GZ_TunnelPieceDef def, vector pos, float yaw)
	{
		float x0 = def.m_vMin[0] + OVERLAP_SHRINK;
		float x1 = def.m_vMax[0] - OVERLAP_SHRINK;
		float z0 = def.m_vMin[2] + OVERLAP_SHRINK;
		float z1 = def.m_vMax[2] - OVERLAP_SHRINK;
		float low = def.m_vMin[1];
		float high = def.m_vMax[1];
		if (def.m_iKind == GZ_TunnelKind.ENTRANCE)
		{
			// the rock round an entry is not tunnel: only the middle counts
			x0 = Math.Max(x0, -1.2);
			x1 = Math.Min(x1, 1.2);
			if (def.m_sName.Contains("Incline"))
			{
				z0 = Math.Max(z0, -3.2);
				z1 = Math.Min(z1, 1.9);
				high = Math.Min(high, 0.2);
			}
			else
			{
				low = Math.Max(low, -0.9);
				high = Math.Min(high, 3.0);
			}
		}

		// a cave plug fills the outlet it closes: only a thin slab at the outlet counts, or it would always "overlap" its own room
		if (def.m_sName.Contains("Cave_Plug_"))
		{
			x0 = -0.3;
			x1 = 0.3;
			z0 = -0.3;
			z1 = 0.3;
		}

		if (x1 < x0)
		{
			x0 = (x0 + x1) * 0.5;
			x1 = x0;
		}

		if (z1 < z0)
		{
			z0 = (z0 + z1) * 0.5;
			z1 = z0;
		}

		GZ_HoverFoot foot = new GZ_HoverFoot();
		foot.m_aCorners.Insert(pos + GZ_TunnelGrower.Rot(Vector(x0, 0, z0), yaw));
		foot.m_aCorners.Insert(pos + GZ_TunnelGrower.Rot(Vector(x1, 0, z0), yaw));
		foot.m_aCorners.Insert(pos + GZ_TunnelGrower.Rot(Vector(x1, 0, z1), yaw));
		foot.m_aCorners.Insert(pos + GZ_TunnelGrower.Rot(Vector(x0, 0, z1), yaw));
		foot.m_fY0 = pos[1] + low + OVERLAP_SHRINK;
		foot.m_fY1 = pos[1] + high - OVERLAP_SHRINK;
		return foot;
	}

	//------------------------------------------------------------------------------------------------
	//! Do two boxes in plan overlap? (separating axis test on the edges of both)
	protected bool QuadsOverlap(notnull array<vector> a, notnull array<vector> b)
	{
		for (int pass = 0; pass < 2; pass++)
		{
			array<vector> quad = a;
			if (pass == 1)
				quad = b;

			for (int i = 0; i < 4; i++)
			{
				vector edge = quad[(i + 1) % 4] - quad[i];
				float nx = -edge[2];
				float nz = edge[0];
				if (nx == 0 && nz == 0)
					continue;

				float minA = 1000000;
				float maxA = -1000000;
				float minB = 1000000;
				float maxB = -1000000;
				for (int k = 0; k < 4; k++)
				{
					float da = a[k][0] * nx + a[k][2] * nz;
					float db = b[k][0] * nx + b[k][2] * nz;
					minA = Math.Min(minA, da);
					maxA = Math.Max(maxA, da);
					minB = Math.Min(minB, db);
					maxB = Math.Max(maxB, db);
				}

				if (maxA < minB || maxB < minA)
					return false;
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void DeleteGhost()
	{
		if (!m_Ghost)
			return;

		// not deleted: deleting tunnel pieces in the editor damages the Workbench's memory (see GZ_EditorPark)
		GZ_EditorPark.Give(m_Ghost, m_sGhostPrefab);
		m_Ghost = null;
	}

	//------------------------------------------------------------------------------------------------
	//! The selected entry as a see-through copy in the world (a local entity with the ghost material, gone again when the
	//! selection changes or the menu closes). If the prefab can't be spawned, the box of the piece is drawn instead.
	protected void ShowGhost()
	{
		DeleteGhost();
		GZ_MenuEntry entry = SelectedEntry();
		if (!entry)
			return;

		ResourceName prefab = entry.m_Cat.m_aPieces[entry.m_iPiece].m_sPrefab;

		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		params.Transform[0] = GZ_TunnelGrower.Rot("1 0 0", entry.m_fYaw);
		params.Transform[1] = "0 1 0";
		params.Transform[2] = GZ_TunnelGrower.Rot("0 0 1", entry.m_fYaw);
		params.Transform[3] = entry.m_vPos;
		m_Ghost = GZ_EditorPark.Take(prefab, m_API.GetWorld(), params);
		m_sGhostPrefab = prefab;
		if (m_Ghost)
			SCR_Global.SetMaterial(m_Ghost, GHOST_MATERIAL, true);
	}

	//------------------------------------------------------------------------------------------------
	//! Extend a placed K_Shaft vertically up to the terrain surface: segments, then the collar (the upright end of the shaft, its lip
	//! on the ground, hanging into the top segment so that any height fits), then the spoil heap round it, tilted with the slope
	protected void ExtendKarezShaftToSurface(vector piecePos, float pieceYawDeg, int layer)
	{
		vector axes[3];
		Math3D.AnglesToMatrix(Vector(pieceYawDeg * m_fYawSign, 0, 0), axes);
		vector shaftPos = piecePos + Vector(0, 0, 2.0).Multiply3(axes);

		float surfaceY;
		if (!m_API.TryGetTerrainSurfaceY(shaftPos[0], shaftPos[2], surfaceY))
			return;

		float lipY = GZ_KarezHead.OriginY(m_API, shaftPos, surfaceY);
		float curY = piecePos[1] + 2.50;
		float depth = lipY - piecePos[1];		// the ground over the gallery floor
		if (lipY - curY < 0.88)
		{
			SetHud(string.Format("Air shaft: the ground is only %1 m over this gallery floor, it needs 3.4 m", depth.ToString(-1, 1)));
			Print("GZ_TunnelSnapTool: K_Shaft at " + piecePos.ToString() + " lies too close under the ground for a shaft: no segments and no head placed", LogLevel.WARNING);
			return;
		}

		// a collar must not hang below the crown of the gallery (1.65 m over the floor): right under the ground a short one does it
		ResourceName collar = "{FFCF393DEEB6BDDB}Prefabs/Tunnels/Karez/Karez_ShaftCollar.et";
		if (depth < 4.10)
			collar = "{EEB5EB0DDF54ED62}Prefabs/Tunnels/Karez/Karez_ShaftCollar_17.et";
		else if (depth < 4.90)
			collar = "{031AE9B6DCE97CE3}Prefabs/Tunnels/Karez/Karez_ShaftCollar_25.et";

		while (lipY - curY > 3.2)
		{
			if (lipY - curY >= 5.2)
			{
				m_API.CreateEntity("{AB2F4A59435F3A19}Prefabs/Tunnels/Karez/Karez_ShaftSeg_4.et", "", layer, null, Vector(shaftPos[0], curY, shaftPos[2]), vector.Zero);
				curY += 4.0;
			}
			else
			{
				m_API.CreateEntity("{C81A1FD1C70E0135}Prefabs/Tunnels/Karez/Karez_ShaftSeg_2.et", "", layer, null, Vector(shaftPos[0], curY, shaftPos[2]), vector.Zero);
				curY += 2.0;
			}
		}

		m_API.CreateEntity(collar, "", layer, null, Vector(shaftPos[0], lipY, shaftPos[2]), vector.Zero);
		GZ_KarezHead.Place(m_API, shaftPos, surfaceY, layer);		// follows the slope (user 2026-12-22); was flat
		Print(string.Format("GZ_TunnelSnapTool: air shaft at %1: cut a small hole in the terrain there (Terrain Tool, Hole), inside the spoil heap", shaftPos.ToString()));
	}

	//------------------------------------------------------------------------------------------------
	//! Log a karez gallery piece whose crown or probe box comes near the surface: a probe volume that reaches the terrain darkens it
	protected void WarnKarezCover(string name, vector piecePos, float pieceYawDeg)
	{
		if (name.IndexOf("K_") != 0 || name.IndexOf("K_Outlet") == 0)
			return;

		vector axes[3];
		Math3D.AnglesToMatrix(Vector(pieceYawDeg * m_fYawSign, 0, 0), axes);
		for (int i = 0; i < 3; i++)
		{
			vector at = piecePos + Vector(0, 0, i * 2.0).Multiply3(axes);
			float ground;
			if (m_API.TryGetTerrainSurfaceY(at[0], at[2], ground) && ground < at[1] + 2.4)
			{
				Print(string.Format("GZ_TunnelSnapTool: %1 at %2 has only %3 m of ground over its floor: it needs 2.4 m, or its light probe darkens the terrain", name, piecePos.ToString(), ground - at[1]), LogLevel.WARNING);
				return;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Place the selected entry for real (one undo step), select it, and carry on from its far opening when there is just one
	protected void PlaceSelected()
	{
		GZ_MenuEntry entry = SelectedEntry();
		if (!entry)
			return;

		GZ_TunnelPieceDef def = entry.m_Cat.m_aPieces[entry.m_iPiece];
		string targetName = m_aWorld[m_iMenuWorld].m_sName;
		int targetSocket = m_iMenuSocket;
		vector heading = m_vMenuDir;
		vector fromPos = m_vMenuPos;
		GZ_TunnelSocketDef fromDef = m_MenuDef;
		CloseMenu();

		int layer = m_API.GetCurrentEntityLayerId();
		m_API.BeginEntityAction("Entrance snap: add piece");
		IEntitySource mouthSrc;
		string mouthName;
		if (entry.m_iMouth >= 0)
		{
			mouthName = entry.m_Cat.m_aPieces[entry.m_iMouth].m_sName;
			mouthSrc = m_API.CreateEntity(entry.m_Cat.m_aPieces[entry.m_iMouth].m_sPrefab, "", layer, null, entry.m_vMouthPos, Vector(0, entry.m_fMouthYaw * m_fYawSign, 0));
			if (!mouthSrc)
				Print("GZ_TunnelSnapTool: CreateEntity failed for " + mouthName + ", the joint stays open", LogLevel.WARNING);
		}

		IEntitySource src = m_API.CreateEntity(def.m_sPrefab, "", layer, null, entry.m_vPos, Vector(0, entry.m_fYaw * m_fYawSign, 0));
		if (src)
			WarnKarezCover(def.m_sName, entry.m_vPos, entry.m_fYaw);
		if (src && def.m_sName == "K_Shaft")
			ExtendKarezShaftToSurface(entry.m_vPos, entry.m_fYaw, layer);
		m_API.EndEntityAction();
		if (!src)
		{
			SetHud("Could not create " + def.m_sName);
			Print("GZ_TunnelSnapTool: CreateEntity failed for " + def.m_sPrefab, LogLevel.WARNING);
			Redraw();
			return;
		}

		float signBefore = m_fYawSign;
		CheckYawSign(src, entry.m_vPos, entry.m_fYaw);
		if (mouthSrc && signBefore != m_fYawSign)
		{
			m_API.BeginEntityAction("Entrance snap (rotation fix)");
			ApplyPose(mouthSrc, entry.m_vMouthPos, entry.m_fMouthYaw);
			m_API.EndEntityAction();
		}

		m_API.SetEntitySelection(src);
		if (mouthSrc)
		{
			Print(string.Format("GZ_TunnelSnapTool: %1 put between %2 and %3", mouthName, targetName, def.m_sName));
			CaveWireHook(mouthSrc, mouthName);
		}

		CaveWireHook(src, def.m_sName);
		m_sLastAsset = def.m_sName;
		m_fLastTurn = entry.m_fTurn;
		m_iLastMove = entry.m_iMove;
		m_iLastLevel = LevelOf(entry);
		Print(string.Format("GZ_TunnelSnapTool: placed %1 (opening %2) onto %3 opening %4", def.m_sName, entry.m_iSocket + 1, targetName, targetSocket + 1));

		// take the new piece into the picture, then see what is left open on it
		RefreshWorld();
		int added = -1;
		foreach (int w, GZ_HoverPiece piece : m_aWorld)
		{
			if (piece.m_Src == src)
				added = w;
		}

		array<GZ_HoverSocket> open = {};
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (socket.m_iWorld == added && IsFree(socket))
				open.Insert(socket);
		}

		m_iHover = -1;
		m_sHoverKey = "";
		m_bCycling = false;
		GZ_HoverSocket next = NextEndAfter(added, heading, fromPos, fromDef);
		if (!next)
		{
			Redraw();
			if (m_bKarezOnly && fromDef && fromDef.m_iSize == GZ_TunnelSize.K)
				SetHud("Placed " + def.m_sName + ": no free karez end left (N: the other open ends)");
			else
				SetHud("Placed " + def.m_sName + ": no free opening left anywhere");

			return;
		}

		if (m_bChain)
		{
			OpenMenu(next);
			return;
		}

		m_vLastEnd = next.m_vPos;
		Redraw();
		SetHud(string.Format("Placed %1 (%2 free openings on it). Next open end: %3, opening %4: click it, or N for another", def.m_sName, open.Count(), m_aWorld[next.m_iWorld].m_sName, next.m_iSocket + 1));
	}

	//------------------------------------------------------------------------------------------------
	//! What a two-opening piece does from the opening it is joined by: its length ahead, the turn, the climb
	protected string Describe(GZ_MenuEntry entry, GZ_TunnelSocketDef farSocket, vector pos, float yaw)
	{
		vector farPos = pos + GZ_TunnelGrower.Rot(farSocket.m_vPos, yaw);
		vector farDir = GZ_TunnelGrower.Rot(farSocket.m_vDir, yaw);
		vector right = Vector(m_vMenuDir[2], 0, -m_vMenuDir[0]);
		float along = vector.Dot(farPos - m_vMenuPos, m_vMenuDir);
		float turn = Math.AbsFloat(GZ_TunnelConnect.Wrap(GZ_TunnelGrower.YawOf(farDir) - GZ_TunnelGrower.YawOf(m_vMenuDir)));
		float rise = farPos[1] - m_vMenuPos[1];
		bool toTheRight = vector.Dot(farDir, right) > 0;
		entry.m_bSteer = true;
		entry.m_fAhead = along;
		entry.m_fRise = rise;
		entry.m_fTurn = turn;
		if (!toTheRight)
			entry.m_fTurn = -turn;

		string text;
		if (turn < 5)
			text = "straight";
		else if (turn > 170)
			text = "U-turn";
		else
		{
			string side = "left";
			if (toTheRight)
				side = "right";

			int turnDeg = Math.Round(turn);
			text = turnDeg.ToString() + " deg " + side;
		}

		int ahead = Math.Round(along);
		text = text + ", " + ahead.ToString() + " m ahead";
		if (rise > 0.3)
			text = text + ", " + rise.ToString(-1, 1) + " m up";
		else if (rise < -0.3)
		{
			float down = -rise;
			text = text + ", " + down.ToString(-1, 1) + " m down";
		}

		return text;
	}

	//------------------------------------------------------------------------------------------------
	//! Where to carry on after placing a piece: its own free opening that keeps the heading best, else the nearest other open end
	//! (a karez goes on at a karez end, everything else never at one)
	protected GZ_HoverSocket NextEndAfter(int added, vector heading, vector fromPos, GZ_TunnelSocketDef fromDef)
	{
		GZ_HoverSocket best;
		float bestScore = float.INFINITY;
		float headingYaw = GZ_TunnelGrower.YawOf(heading);
		foreach (GZ_HoverSocket socket : m_aFrontier)
		{
			if (KarezApart(fromDef, socket.m_Def))
				continue;

			float score;
			if (socket.m_iWorld == added)
				score = Math.AbsFloat(GZ_TunnelConnect.Wrap(GZ_TunnelGrower.YawOf(socket.m_vDir) - headingYaw));
			else
				score = 1000 + vector.Distance(socket.m_vPos, fromPos);

			if (score < bestScore)
			{
				best = socket;
				bestScore = score;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	protected string GroupName(int group)
	{
		if (group == 0 && m_MenuDef && m_MenuDef.m_iSize == GZ_TunnelSize.K)
			return "Karez";

		array<string> names = {"Normal tunnel", "Dripstone cave", "Rooms, junctions and doorways", "Entries", "Tunnel-to-cave breakthroughs", "Ends and caps", "Entrance adapters"};
		if (group < 0 || group >= names.Count())
			return "Other";

		return names[group];
	}

	//------------------------------------------------------------------------------------------------
	//! The generic kind a piece belongs to: from its theme (dug / cave / mix) and its kind
	protected int GroupOf(GZ_TunnelPieceDef def)
	{
		// TT_Adapter_*: entrance pieces between the new dug tunnel ring and the old cave opening ring
		if (def.m_sName.Contains("Adapter"))
			return 6;

		// the cave plugs sit with the other ends and caps
		if (def.m_sName.Contains("Cave_Plug_"))
			return 5;

		int theme = GZ_TunnelCatalog.ThemeOf(def.m_sName);
		if (theme == GZ_TunnelTheme.MIX)
			return 4;

		if (theme == GZ_TunnelTheme.CAVE)
			return 1;

		if (def.m_iKind == GZ_TunnelKind.ENTRANCE)
			return 3;

		if (def.m_iKind == GZ_TunnelKind.ROOM || def.m_iKind == GZ_TunnelKind.DOORWAY)
			return 2;

		if (def.m_iKind == GZ_TunnelKind.CAP || def.m_iKind == GZ_TunnelKind.DOORCAP)
			return 5;

		return 0;
	}


	//------------------------------------------------------------------------------------------------
	override void OnMouseMoveEvent(float x, float y)
	{
		m_fMouseX = x;
		m_fMouseY = y;
		CheckTypeRow();
		if (m_DragSrc && !m_bDragging && Math.AbsFloat(x - m_fDragX) + Math.AbsFloat(y - m_fDragY) > DRAG_PIXELS)
		{
			m_bDragging = true;
			m_sHoverKey = "";
			Redraw();
			ShowHint();
		}

		if (!m_Hud && EnsureHud())
		{
			LoadCatalog();
			ShowHint();
		}

		int now = System.GetTickCount();
		if (now - m_iLastHover < HOVER_INTERVAL_MS)
			return;

		m_iLastHover = now;
		UpdateHover(x, y);
	}

	//------------------------------------------------------------------------------------------------
	protected string ShortName(string name)
	{
		if (name.IndexOf("TT_") == 0)
			return name.Substring(3, name.Length() - 3);

		return name;
	}

	//------------------------------------------------------------------------------------------------
	//! Build the assets that fit the open end: every piece of its kit with all the sides (openings) it can be joined by
	protected void BuildMenu()
	{
		m_aAssets.Clear();
		m_aFoot.Clear();
		m_iMenuHidden = 0;
		map<string, int> counts = new map<string, int>();
		foreach (GZ_HoverPiece placed : m_aWorld)
		{
			string placedName = placed.m_Cat.m_aPieces[placed.m_iPiece].m_sName;
			int so_far;
			counts.Find(placedName, so_far);
			counts.Set(placedName, so_far + 1);
			IEntity entity = m_API.SourceToEntity(placed.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			m_aFoot.Insert(Footprint(placed.m_Cat.m_aPieces[placed.m_iPiece], mat[3], GZ_TunnelGrower.YawOf(mat[2])));
		}

		string menuTargetName = m_MenuCat.m_aPieces[m_aWorld[m_iMenuWorld].m_iPiece].m_sName;
		bool caveOutlet = IsCaveOpening(menuTargetName, m_iMenuSocket);
		foreach (int p, GZ_TunnelPieceDef def : m_MenuCat.m_aPieces)
		{
			// a cave plug closes cave outlets only
			if (def.m_sName.Contains("Cave_Plug_") && !caveOutlet)
				continue;

			if (m_bKarezOnly && IsKarezLink(def))
				continue;

			GZ_Asset asset;
			foreach (int s, GZ_TunnelSocketDef socket : def.m_aSockets)
			{
				// a tunnel piece on a cave opening or a cave piece on a tunnel opening goes through a mouthpiece, which is placed along with it.
				// Its ring has the size of the tunnel's side, so the cave can also join a crouch or prone tunnel
				int mouth = -1;
				if (def.m_sName.IndexOf("Adapter_") != 0 && IsCaveOpening(def.m_sName, s) != caveOutlet && socket.m_iRole == GZ_TunnelRole.PATH && m_MenuDef.m_iRole == GZ_TunnelRole.PATH)
				{
					int ring = m_MenuDef.m_iSize;
					if (caveOutlet)
						ring = socket.m_iSize;

					mouth = MouthFor(m_MenuCat, ring, m_aWorld.Count() + p);
				}

				if (mouth < 0 && !Fits(socket, m_MenuDef))
					continue;

				// cave mouthpieces: the room end (bone "2") goes on a cave room's outlet and nowhere else, the ring end (bone "1") never on a cave opening
				if (def.m_sName.IndexOf("Adapter_Mouth_") == 0)
				{
					if (socket.m_sBone == "2" && !menuTargetName.Contains("Cave_Shell_") && !menuTargetName.Contains("Cave_Link_"))
						continue;

					if (socket.m_sBone == "1" && caveOutlet)
						continue;
				}

				if (menuTargetName.IndexOf("Adapter_Mouth_") == 0 && caveOutlet && !def.m_sName.Contains("Cave_Shell_") && !def.m_sName.Contains("Cave_Link_"))
					continue;

				// cave links go on cave openings only, and only cave pieces go on a link's end
				if (def.m_sName.Contains("Cave_Link_") && !caveOutlet)
					continue;

				if (menuTargetName.Contains("Cave_Link_") && !def.m_sName.Contains("Cave_") && def.m_sName.IndexOf("Adapter_Mouth_") != 0)
					continue;

				vector pos;
				float yaw;
				vector joinPos = m_vMenuPos;
				vector joinDir = m_vMenuDir;
				vector mouthPos;
				float mouthYaw;
				if (mouth >= 0)
				{
					// opening 0 is the ring, 1 the cave end
					GZ_TunnelPieceDef mouthDef = m_MenuCat.m_aPieces[mouth];
					int nearEnd = 0;
					if (caveOutlet)
						nearEnd = 1;

					GZ_TunnelGrower.Attach(joinPos, joinDir, mouthDef.m_aSockets[nearEnd], mouthPos, mouthYaw);
					joinPos = mouthPos + GZ_TunnelGrower.Rot(mouthDef.m_aSockets[1 - nearEnd].m_vPos, mouthYaw);
					joinDir = GZ_TunnelGrower.Rot(mouthDef.m_aSockets[1 - nearEnd].m_vDir, mouthYaw);
				}

				GZ_TunnelGrower.Attach(joinPos, joinDir, socket, pos, yaw);
				bool duplicate = false;
				if (asset)
				{
					foreach (GZ_MenuEntry known : asset.m_aSides)
					{
						if (SamePlacement(def, known.m_vPos, known.m_fYaw, pos, yaw))
						{
							duplicate = true;
							break;
						}
					}
				}

				if (duplicate)
					continue;

				GZ_MenuEntry entry = new GZ_MenuEntry();
				entry.m_Cat = m_MenuCat;
				entry.m_iPiece = p;
				entry.m_iSocket = s;
				entry.m_vPos = pos;
				entry.m_fYaw = yaw;
				entry.m_iMouth = mouth;
				entry.m_vMouthPos = mouthPos;
				entry.m_fMouthYaw = mouthYaw;
				int placedCount;
				counts.Find(def.m_sName, placedCount);
				entry.m_iPlaced = placedCount;
				string named = def.m_sName + "  x" + placedCount.ToString();
				entry.m_sLabel = named;
				if (def.m_aSockets.Count() > 2)
					entry.m_sLabel = string.Format("%1  (its opening %2, %3 more exits)", named, s + 1, def.m_aSockets.Count() - 1);
				else if (def.m_aSockets.Count() == 2)
				{
					entry.m_sLabel = named + "   " + Describe(entry, def.m_aSockets[1 - s], pos, yaw);
					if (def.m_sName.IndexOf("Adapter_Mine") == 0)
					{
						if (s == 0)
							entry.m_sLabel = named + "   tunnel end joins here, the other end goes into a mine junction's side branch";
						else
							entry.m_sLabel = named + "   sits in the mine's side branch, tunnel end stays free";
					}
					else if (def.m_sName.Contains("Adapter"))
					{
						if (s == 0)
							entry.m_sLabel = named + "   dug-tunnel end joins here, cave end stays free";
						else
							entry.m_sLabel = named + "   cave end joins here, dug-tunnel end stays free";
					}
				}

				if (mouth >= 0)
					entry.m_sLabel = entry.m_sLabel + "   + " + m_MenuCat.m_aPieces[mouth].m_sName + " in between";

				// what the passage is after this piece (a two-opening piece: its other opening; otherwise the piece's size)
				entry.m_iGroup = GroupOf(def);
				int farSize = def.m_iSize;
				if (def.m_aSockets.Count() == 2)
					farSize = def.m_aSockets[1 - s].m_iSize;

				if (farSize == GZ_TunnelSize.C || farSize == GZ_TunnelSize.K)
					entry.m_iMove = 1;
				else if (farSize == GZ_TunnelSize.P)
					entry.m_iMove = 2;

				GZ_HoverFoot mine = Footprint(def, pos, yaw);
				foreach (GZ_HoverFoot standing : m_aFoot)
				{
					if (mine.m_fY1 < standing.m_fY0 || mine.m_fY0 > standing.m_fY1)
						continue;

					if (QuadsOverlap(mine.m_aCorners, standing.m_aCorners))
					{
						entry.m_bOverlaps = true;
						break;
					}
				}

				if (entry.m_bOverlaps)
				{
					if (m_bHideOverlaps)
					{
						m_iMenuHidden++;
						continue;
					}

					entry.m_sLabel = entry.m_sLabel + "   [overlaps]";
				}

				if (!asset)
				{
					asset = new GZ_Asset();
					asset.m_Cat = m_MenuCat;
					asset.m_iPiece = p;
					asset.m_sName = def.m_sName;
					asset.m_iGroup = entry.m_iGroup;
					asset.m_iMove = entry.m_iMove;
					asset.m_iPlaced = placedCount;
				}

				asset.m_aSides.Insert(entry);
			}

			if (asset)
			{
				// an adapter offers first the end that fits this opening: the cave end onto a cave opening, else the dug-tunnel end
				if (def.m_sName.Contains("Adapter") && asset.m_aSides.Count() == 2)
				{
					string targetName = m_MenuCat.m_aPieces[m_aWorld[m_iMenuWorld].m_iPiece].m_sName;
					if (GZ_TunnelCatalog.ThemeOf(targetName) == GZ_TunnelTheme.CAVE)
						asset.m_aSides.SwapItems(0, 1);
				}

				m_aAssets.Insert(asset);
			}
		}

		SortAssets();
	}

	//------------------------------------------------------------------------------------------------
	//! Order the assets by kind, then walk / crouch / prone, and give each a small glyph of what it does
	protected void SortAssets()
	{
		array<ref GZ_Asset> sorted = {};
		for (int g = 0; g < GROUP_COUNT; g++)
		{
			for (int r = 0; r < 3; r++)
			{
				foreach (GZ_Asset asset : m_aAssets)
				{
					if (asset.m_iGroup == g && asset.m_iMove == r)
						sorted.Insert(asset);
				}
			}
		}

		m_aAssets.Clear();
		foreach (GZ_Asset copy : sorted)
		{
			bool left = false;
			bool right = false;
			bool uturn = false;
			int exits = 0;
			foreach (GZ_MenuEntry side : copy.m_aSides)
			{
				if (!side.m_bSteer)
				{
					exits = copy.m_Cat.m_aPieces[copy.m_iPiece].m_aSockets.Count() - 1;
					continue;
				}

				if (Math.AbsFloat(side.m_fTurn) > 170)
					uturn = true;
				else if (side.m_fTurn >= 5)
					right = true;
				else if (side.m_fTurn <= -5)
					left = true;
			}

			if (exits > 0)
				copy.m_sGlyph = "*" + exits.ToString();
			else if (uturn)
				copy.m_sGlyph = "U";
			else if (left && right)
				copy.m_sGlyph = "<>";
			else if (right)
				copy.m_sGlyph = ">";
			else if (left)
				copy.m_sGlyph = "<";
			else
				copy.m_sGlyph = "^";

			m_aAssets.Insert(copy);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Start placing at one free opening: what fits there, the piece placed last (or the longest straight) selected, the preview
	protected void OpenMenu(GZ_HoverSocket target)
	{
		ForgetPath();
		CloseMenu();
		GZ_HoverPiece targetPiece = m_aWorld[target.m_iWorld];
		m_iMenuWorld = target.m_iWorld;
		m_iMenuSocket = target.m_iSocket;
		m_MenuCat = targetPiece.m_Cat;
		m_MenuDef = target.m_Def;
		m_vMenuPos = target.m_vPos;
		m_vMenuDir = target.m_vDir;
		m_vLastEnd = target.m_vPos;
		BuildMenu();
		m_iHover = -1;
		m_sHoverKey = "";
		if (m_aAssets.IsEmpty())
		{
			if (m_iMenuHidden > 0)
				SetHud(string.Format("Everything that fits %1, opening %2 would overlap (%3 pieces hidden): O shows them", targetPiece.m_sName, target.m_iSocket + 1, m_iMenuHidden));
			else
				SetHud(string.Format("Nothing in the catalog fits %1, opening %2 (size or kind)", targetPiece.m_sName, target.m_iSocket + 1));

			Redraw();
			DrawMenu();
			return;
		}

		m_bMenuOpen = true;
		InitialSelection();
		Redraw();
		ShowGhost();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! Go on building at the first free opening of this piece (the cave kit hands over here after it placed a mouthpiece). False: it has none
	bool OpenAt(IEntitySource src)
	{
		if (!src || !EnsureHud() || !LoadCatalog())
			return false;

		RefreshWorld();
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			if (m_aWorld[socket.m_iWorld].m_Src != src || !IsFree(socket))
				continue;

			OpenMenu(socket);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void CloseMenu()
	{
		m_bMenuOpen = false;
		m_bTypeOpen = false;
		m_aAssets.Clear();
		m_aRows.Clear();
		m_aFoot.Clear();
		DeleteGhost();
	}

	//------------------------------------------------------------------------------------------------
	//! The side of the selected piece that is highlighted (null when nothing is being placed)
	protected GZ_MenuEntry SelectedEntry()
	{
		if (!m_bMenuOpen || m_iAsset < 0 || m_iAsset >= m_aAssets.Count())
			return null;

		GZ_Asset asset = m_aAssets[m_iAsset];
		if (m_iSide < 0 || m_iSide >= asset.m_aSides.Count())
			return null;

		return asset.m_aSides[m_iSide];
	}

	//------------------------------------------------------------------------------------------------
	//! 1: the piece leads up, -1: down, 0: stays level
	protected int LevelOf(GZ_MenuEntry entry)
	{
		if (entry.m_fRise > 0.3)
			return 1;

		if (entry.m_fRise < -0.3)
			return -1;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! Which side of a piece comes nearest to a turn, a walk / crouch / prone kind and a direction up or down
	protected int PickSide(GZ_Asset asset, float turn, int move, int level)
	{
		int best = 0;
		float bestScore = 100000;
		foreach (int s, GZ_MenuEntry entry : asset.m_aSides)
		{
			float score = 0;
			if (entry.m_iMove != move)
				score += 10000;

			if (LevelOf(entry) != level)
				score += 1000;

			if (entry.m_bSteer)
				score += Math.AbsFloat(entry.m_fTurn - turn);

			if (score < bestScore)
			{
				bestScore = score;
				best = s;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! The piece placed last again (the side nearest its turn), else the longest straight walking piece
	protected void InitialSelection()
	{
		m_iAsset = 0;
		m_iSide = 0;
		int found = -1;
		if (!m_sLastAsset.IsEmpty())
		{
			foreach (int i, GZ_Asset known : m_aAssets)
			{
				if (known.m_sName == m_sLastAsset)
					found = i;
			}
		}

		if (found >= 0)
		{
			m_iAsset = found;
			m_iSide = PickSide(m_aAssets[found], m_fLastTurn, m_iLastMove, m_iLastLevel);
			return;
		}

		int stance = 0;		// the open end's own: a karez end began with the first piece of the list, whatever it was
		if (m_MenuDef.m_iSize == GZ_TunnelSize.C || m_MenuDef.m_iSize == GZ_TunnelSize.K)
			stance = 1;
		else if (m_MenuDef.m_iSize == GZ_TunnelSize.P)
			stance = 2;

		float bestAhead = -1;
		foreach (int a, GZ_Asset candidate : m_aAssets)
		{
			foreach (int s, GZ_MenuEntry entry : candidate.m_aSides)
			{
				if (!entry.m_bSteer || entry.m_iMove != stance || Math.AbsFloat(entry.m_fTurn) > 1)
					continue;

				// of a K_Shaft and a K_Straight_4 as long, the plain one
				if (entry.m_fAhead > bestAhead + 0.01 || (entry.m_fAhead > bestAhead - 0.01 && candidate.m_sName.Contains("Straight") && !m_aAssets[m_iAsset].m_sName.Contains("Straight")))
				{
					bestAhead = entry.m_fAhead;
					m_iAsset = a;
					m_iSide = s;
				}
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void SelectVariant(int asset, int side)
	{
		m_iAsset = asset;
		m_iSide = side;
		ShowGhost();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! + / -: a piece that leads up / down. The selected piece turned round if it does that, else a slope (the plain
	//! one before its variants) of the open end's size, else any piece that changes height that way
	protected void LevelStep(int level)
	{
		GZ_MenuEntry current = SelectedEntry();
		if (!current)
			return;

		if (LevelOf(current) == level)
		{
			SetHud("Already leads that way (PgUp / PgDn: other pieces)");
			return;
		}

		// the size of the open end, not of the selected piece: that one may be a transition into another size
		int stance = 0;
		if (m_MenuDef.m_iSize == GZ_TunnelSize.C || m_MenuDef.m_iSize == GZ_TunnelSize.K)
			stance = 1;
		else if (m_MenuDef.m_iSize == GZ_TunnelSize.P)
			stance = 2;

		int group = m_aAssets[m_iAsset].m_iGroup;
		int bestAsset = -1;
		int bestSide = -1;
		float bestScore = 1000000;
		foreach (int a, GZ_Asset asset : m_aAssets)
		{
			foreach (int s, GZ_MenuEntry entry : asset.m_aSides)
			{
				if (entry.m_iMove != stance || LevelOf(entry) != level)
					continue;

				float score = Math.AbsFloat(entry.m_fTurn) + 0.01 * asset.m_sName.Length();
				if (a != m_iAsset)
				{
					score += 1000;
					if (asset.m_iGroup != group)
						score += 1000;
				}

				if (!asset.m_sName.Contains("Slope"))
					score += 3000;

				if (score < bestScore)
				{
					bestScore = score;
					bestAsset = a;
					bestSide = s;
				}
			}
		}

		if (bestAsset < 0)
		{
			string way = "down";
			if (level > 0)
				way = "up";

			SetHud("No piece leading " + way + " fits this open end");
			return;
		}

		SelectVariant(bestAsset, bestSide);
	}

	//------------------------------------------------------------------------------------------------
	//! V: the next / previous side of the same piece (another of its openings joins the open end)
	protected void CycleSide(int dir)
	{
		GZ_MenuEntry current = SelectedEntry();
		if (!current)
			return;

		int count = m_aAssets[m_iAsset].m_aSides.Count();
		if (count < 2)
		{
			SetHud("This piece has only one side that fits here");
			return;
		}

		SelectVariant(m_iAsset, (m_iSide + dir + count) % count);
	}

	//------------------------------------------------------------------------------------------------
	//! W / C / P: the walking / crouching / proning piece nearest the current one (same turn, same kind if possible)
	protected void StanceJump(int move)
	{
		GZ_MenuEntry current = SelectedEntry();
		int bestAsset = -1;
		int bestSide = -1;
		float bestScore = 100000;
		foreach (int a, GZ_Asset asset : m_aAssets)
		{
			foreach (int s, GZ_MenuEntry entry : asset.m_aSides)
			{
				if (entry.m_iMove != move)
					continue;

				float score = 0;
				if (current)
				{
					if (entry.m_bSteer && current.m_bSteer)
						score += Math.AbsFloat(entry.m_fTurn - current.m_fTurn);

					if (entry.m_iGroup != current.m_iGroup)
						score += 500;
				}

				if (score < bestScore)
				{
					bestScore = score;
					bestAsset = a;
					bestSide = s;
				}
			}
		}

		if (bestAsset < 0)
		{
			array<string> names = {"walking", "crouching", "prone"};
			SetHud("No " + names[move] + " piece fits this open end");
			return;
		}

		SelectVariant(bestAsset, bestSide);
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowHint()
	{
		DrawMenu();
		if (m_bDragging)
		{
			SetHud("Path: let go over the opening it should lead to (anywhere else cancels)");
			return;
		}

		if (m_bMenuOpen)
		{
			GZ_MenuEntry chosen = SelectedEntry();
			if (chosen)
			{
				string warning = "";
				if (chosen.m_bOverlaps)
					warning = "WARNING, overlaps a placed piece (maybe a false alarm): ";

				GZ_Asset asset = m_aAssets[m_iAsset];
				SetHud(warning + GroupName(asset.m_iGroup) + ": " + chosen.m_sLabel + string.Format("   [side %1/%2]", m_iSide + 1, asset.m_aSides.Count()) + m_sNote);
			}

			return;
		}

		GZ_HoverSocket picked = PickedSocket();
		if (!picked)
		{
			if (m_iHover >= 0)
			{
				GZ_HoverSocket over = m_aAll[m_iHover];
				if (m_bMenuMode)
					SetHud(string.Format("Entrance snap: click to place a piece at %1, opening %2", m_aWorld[over.m_iWorld].m_sName, over.m_iSocket + 1));
				else
					SetHud(string.Format("Entrance snap: click to MOVE %1, opening %2", m_aWorld[over.m_iWorld].m_sName, over.m_iSocket + 1));
			}
			else
			{
				if (m_bMenuMode)
					SetHud("Entrance snap: N picks an open end, or click one" + m_sNote);
				else
					SetHud("Entrance snap: point at a free opening of the piece that should MOVE and click (M: placing instead)" + m_sNote);
			}

			return;
		}

		string head = string.Format("Moving %1 (opening %2)", m_aWorld[picked.m_iWorld].m_sName, picked.m_iSocket + 1);
		if (m_iHover < 0)
		{
			SetHud(head + ": point at the free opening it should join and click (Esc: cancel)");
			return;
		}

		GZ_HoverSocket target = m_aAll[m_iHover];
		string where = string.Format("%1, opening %2", m_aWorld[target.m_iWorld].m_sName, target.m_iSocket + 1);
		if (m_sWhy != "")
			SetHud(head + " -> " + where + ": does NOT fit, " + m_sWhy);
		else
			SetHud(head + " -> " + where + ": click to join");
	}

	//------------------------------------------------------------------------------------------------
	//! Keys N / B: the next / previous open end, nearest first from where the walk began; the placement starts there.
	//! Clicking an opening by hand ends the walk.
	protected void JumpEnd(int dir)
	{
		if (m_aFrontier.IsEmpty())
		{
			SetHud("No open end in the world");
			return;
		}

		if (!m_bCycling)
		{
			m_bCycling = true;
			m_iEndCycle = -1;
			m_vCycleAnchor = m_vLastEnd;
			if (m_bMenuOpen)
				m_vCycleAnchor = m_vMenuPos;
			else if (m_vLastEnd == vector.Zero)
			{
				BaseWorld world = m_API.GetWorld();
				vector mat[4];
				world.GetCamera(world.GetCurrentCameraId(), mat);
				m_vCycleAnchor = mat[3];
			}
		}

		array<GZ_HoverSocket> ends = {};
		array<float> distances = {};
		foreach (GZ_HoverSocket socket : m_aFrontier)
		{
			float distance = vector.Distance(socket.m_vPos, m_vCycleAnchor);
			if (distance < 1 && m_bMenuOpen)
				continue;

			if (m_bMenuOpen && KarezApart(m_MenuDef, socket.m_Def))
				continue;

			int at = ends.Count();
			while (at > 0 && distances[at - 1] > distance)
			{
				at--;
			}

			ends.InsertAt(socket, at);
			distances.InsertAt(distance, at);
		}

		if (ends.IsEmpty())
		{
			if (m_bKarezOnly && m_bMenuOpen && m_MenuDef.m_iSize == GZ_TunnelSize.K)
				SetHud("No other open karez end (Esc, then N: every open end)");
			else
				SetHud("No other open end");

			return;
		}

		int count = ends.Count();
		if (m_iEndCycle < 0 && dir < 0)
			m_iEndCycle = count - 1;
		else
			m_iEndCycle = (m_iEndCycle + dir + count) % count;

		GZ_HoverSocket target = ends[m_iEndCycle];
		if (m_bMenuMode)
		{
			OpenMenu(target);
			return;
		}

		CloseMenu();
		m_vLastEnd = target.m_vPos;
		m_sHoverKey = "";
		Redraw();
		SetHud(string.Format("Open end %1 of %2: %3, opening %4", m_iEndCycle + 1, count, m_aWorld[target.m_iWorld].m_sName, target.m_iSocket + 1));
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! Key codes are positions on the keyboard: numpad +, the + key of a German layout, the = + key of a US one
	protected bool IsPlusKey(int code)
	{
		return code == 78 || code == 27 || code == 13;
	}

	//------------------------------------------------------------------------------------------------
	//! Numpad -, the - key of a German layout, the - key of a US one
	protected bool IsMinusKey(int code)
	{
		return code == 74 || code == 53 || code == 12;
	}

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		// The first keys that reach the tool are logged, to see which ones the editor keeps for itself (X and Ctrl+X are its own)
		if (m_iKeysLogged < 60 && !isAutoRepeat)
		{
			m_iKeysLogged++;
			int code = key;
			Print(string.Format("GZ_TunnelSnapTool: key %1 (ctrl %2, alt %3, shift %4)", code, GetModifierKeyState(ModifierKey.CONTROL), GetModifierKeyState(ModifierKey.ALT), GetModifierKeyState(ModifierKey.SHIFT)));
		}

		// another random path between the same two openings
		if (!m_bMenuOpen && !m_aPathMade.IsEmpty() && (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN))
		{
			RunPath(true);
			return;
		}

		if (m_PathStart && key == KeyCode.KC_ESCAPE)
		{
			ForgetPath();
			Redraw();
			ShowHint();
			return;
		}

		// any other key of the tool ends "another one": Backspace then removes the selected path, which stays selected until then
		if (key == KeyCode.KC_M || key == KeyCode.KC_N || key == KeyCode.KC_B || key == KeyCode.KC_BACK || key == KeyCode.KC_DELETE || key == KeyCode.KC_ESCAPE)
			ForgetPath();

		if (key == KeyCode.KC_M)
		{
			m_bMenuMode = !m_bMenuMode;
			CloseMenu();
			ClearPick();
			m_sHoverKey = "";
			Redraw();
			if (m_bMenuMode)
				SetHud("Placing: N picks an open end, or click one");
			else
				SetHud("Moving a placed piece: click one of its openings, then the opening it should join (M: back to placing)");

			ShowHint();
			return;
		}

		if (key == KeyCode.KC_N)
		{
			JumpEnd(1);
			return;
		}

		if (key == KeyCode.KC_B)
		{
			JumpEnd(-1);
			return;
		}

		// remove: Backspace (or Delete, if the editor lets it through). X is an editor shortcut
		if (key == KeyCode.KC_BACK || key == KeyCode.KC_DELETE)
		{
			// while an open end is being built on, Backspace means its piece: after placing, the one just placed
			if (m_bMenuOpen && key != KeyCode.KC_DELETE)
				SelectMenuPiece();

			RemoveSelected();
			return;
		}

		if (key == KeyCode.KC_O)
		{
			m_bHideOverlaps = !m_bHideOverlaps;
			if (m_bMenuOpen)
			{
				string keep = m_sLastAsset;
				GZ_MenuEntry current = SelectedEntry();
				if (current)
					m_sLastAsset = m_aAssets[m_iAsset].m_sName;

				BuildMenu();
				if (m_aAssets.IsEmpty())
				{
					m_sLastAsset = keep;
					CloseMenu();
					Redraw();
					SetHud("Nothing fits here without overlapping (O: show the overlapping ones)");
					ShowHint();
					return;
				}

				InitialSelection();
				m_sLastAsset = keep;
				ShowGhost();
			}

			ShowHint();
			return;
		}

		if (m_bMenuOpen)
		{
			if (key != KeyCode.KC_UP && key != KeyCode.KC_DOWN)
				m_bTypeOpen = false;

			if (key == KeyCode.KC_LEFT)
				Steer(-1);
			else if (key == KeyCode.KC_RIGHT)
				Steer(1);
			else if (key == KeyCode.KC_UP)
				KindStep(-1);
			else if (key == KeyCode.KC_DOWN)
				KindStep(1);
			else if (key == KeyCode.KC_PRIOR)
				PieceStep(-1);
			else if (key == KeyCode.KC_NEXT)
				PieceStep(1);
			else if (key == KeyCode.KC_V)
				CycleSide(1);
			else if (IsPlusKey(key))
				LevelStep(1);
			else if (IsMinusKey(key))
				LevelStep(-1);
			else if (key == KeyCode.KC_1)
				StanceJump(0);
			else if (key == KeyCode.KC_2)
				StanceJump(1);
			else if (key == KeyCode.KC_3)
				StanceJump(2);
			else if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
				PlaceSelected();
			else if (key == KeyCode.KC_ESCAPE)
			{
				CloseMenu();
				Redraw();
				ShowHint();
			}

			return;
		}

		if (key != KeyCode.KC_ESCAPE)
			return;

		if (m_PickSrc)
		{
			ClearPick();
			Redraw();
			ShowHint();
			return;
		}

		m_API.ClearEntitySelection();
	}

	//------------------------------------------------------------------------------------------------
	//! Our tunnel kit (Prefabs/Tunnels) is the catalog this tool places
	protected bool LoadCatalog()
	{
		if (!m_aCatalogs.IsEmpty())
			return true;

		m_aUnknown.Clear();
		m_Cache.Clear();
		GZ_TunnelCatalog catalog = new GZ_TunnelCatalog(GZ_TunnelCatalog.KIT_TT);
		catalog.m_bMine = true;
		if (catalog.Get(m_API, false) && !catalog.m_aPieces.IsEmpty())
		{
			m_aCatalogs.Insert(catalog);
			return true;
		}

		SetHud("Entrance snap: no piece catalog yet. Use Rebuild TT catalog in the tool settings.");
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected string GroupShort(int group)
	{
		if (group == 0 && m_MenuDef && m_MenuDef.m_iSize == GZ_TunnelSize.K)
			return "Karez";

		array<string> names = {"Normal tunnel", "Dripstone cave", "Rooms", "Entries", "Cave breakthroughs", "Ends and caps", "Adapters"};
		if (group < 0 || group >= names.Count())
			return "Other";

		return names[group];
	}

	//------------------------------------------------------------------------------------------------
	//! How many pieces of a type fit the open end
	protected int KindPieces(int group)
	{
		int count = 0;
		foreach (GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup == group)
				count++;
		}

		return count;
	}

	//------------------------------------------------------------------------------------------------
	//! How many pieces of the current type have a side that ends walking (0), crouching (1) or prone (2)
	protected int StanceCount(int move)
	{
		if (!SelectedEntry())
			return 0;

		int group = m_aAssets[m_iAsset].m_iGroup;
		int count = 0;
		foreach (GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != group)
				continue;

			foreach (GZ_MenuEntry side : asset.m_aSides)
			{
				if (side.m_iMove == move)
				{
					count++;
					break;
				}
			}
		}

		return count;
	}

	//------------------------------------------------------------------------------------------------
	//! The piece and side of the current type that lean further to one side than the current one (the gentlest turn first),
	//! keeping walk / crouch / prone and, as far as the choice allows, the length
	protected bool FindSteer(int dir, out int bestAsset, out int bestSide)
	{
		bestAsset = -1;
		bestSide = -1;
		GZ_MenuEntry current = SelectedEntry();
		if (!current)
			return false;

		int group = m_aAssets[m_iAsset].m_iGroup;
		float currentTurn = 0;
		float currentAhead = 0;
		if (current.m_bSteer)
		{
			currentTurn = current.m_fTurn;
			currentAhead = current.m_fAhead;
		}

		float smallest = 100000;
		foreach (GZ_Asset first : m_aAssets)
		{
			if (first.m_iGroup != group)
				continue;

			foreach (GZ_MenuEntry entry : first.m_aSides)
			{
				if (!entry.m_bSteer || entry.m_iMove != current.m_iMove)
					continue;

				float step = (entry.m_fTurn - currentTurn) * dir;
				if (step >= 1 && step < smallest)
					smallest = step;
			}
		}

		if (smallest > 99999)
			return false;

		float bestLength = 100000;
		foreach (int a, GZ_Asset second : m_aAssets)
		{
			if (second.m_iGroup != group)
				continue;

			foreach (int s, GZ_MenuEntry candidate : second.m_aSides)
			{
				if (!candidate.m_bSteer || candidate.m_iMove != current.m_iMove)
					continue;

				float lean = (candidate.m_fTurn - currentTurn) * dir;
				if (lean < 1 || lean > smallest + 1)
					continue;

				float length = Math.AbsFloat(candidate.m_fAhead - currentAhead);
				if (length < bestLength)
				{
					bestLength = length;
					bestAsset = a;
					bestSide = s;
				}
			}
		}

		return bestAsset >= 0;
	}

	//------------------------------------------------------------------------------------------------
	//! The piece of a type nearest the current choice (same walk / crouch / prone, nearest turn)
	protected void SelectBestInKind(int group)
	{
		GZ_MenuEntry current = SelectedEntry();
		float turn = 0;
		int move = 0;
		int level = 0;
		if (current)
		{
			move = current.m_iMove;
			level = LevelOf(current);
			if (current.m_bSteer)
				turn = current.m_fTurn;
		}

		int bestAsset = -1;
		int bestSide = 0;
		float best = 100000;
		foreach (int a, GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != group)
				continue;

			int side = PickSide(asset, turn, move, level);
			GZ_MenuEntry entry = asset.m_aSides[side];
			float score = 0;
			if (entry.m_iMove != move)
				score += 1000;

			if (entry.m_bSteer)
				score += Math.AbsFloat(entry.m_fTurn - turn);

			if (score < best)
			{
				best = score;
				bestAsset = a;
				bestSide = side;
			}
		}

		if (bestAsset >= 0)
			SelectVariant(bestAsset, bestSide);
	}

	//------------------------------------------------------------------------------------------------
	//! PageUp / PageDown: the previous / next piece of the current type (the side nearest the current turn)
	protected void PieceStep(int dir)
	{
		GZ_MenuEntry current = SelectedEntry();
		if (!current)
			return;

		int group = m_aAssets[m_iAsset].m_iGroup;
		array<int> members = {};
		int at = 0;
		foreach (int i, GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != group)
				continue;

			if (i == m_iAsset)
				at = members.Count();

			members.Insert(i);
		}

		if (members.Count() < 2)
		{
			SetHud("Only one piece of this type fits this open end");
			return;
		}

		float turn = 0;
		if (current.m_bSteer)
			turn = current.m_fTurn;

		int next = members[(at + dir + members.Count()) % members.Count()];
		SelectVariant(next, PickSide(m_aAssets[next], turn, current.m_iMove, LevelOf(current)));
	}

	//------------------------------------------------------------------------------------------------
	//! Selects (only) the piece whose open end the menu is on
	protected void SelectMenuPiece()
	{
		RefreshWorld();
		m_API.ClearEntitySelection();
		float nearest = 0.3;
		IEntitySource owner;
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			float distance = vector.Distance(socket.m_vPos, m_vMenuPos);
			if (distance >= nearest)
				continue;

			nearest = distance;
			owner = m_aWorld[socket.m_iWorld].m_Src;
		}

		if (owner)
			m_API.SetEntitySelection(owner);
	}

	//------------------------------------------------------------------------------------------------
	//! Backspace: delete the selected pieces of the kit (one undo step); the open end that comes free again where a removed piece was
	//! joined is selected, so a wrong piece is replaced with one more key
	protected void RemoveSelected()
	{
		if (m_aCatalogs.IsEmpty())
			return;

		array<IEntitySource> doomed = {};
		int selected = m_API.GetSelectedEntitiesCount();
		for (int i = 0; i < selected; i++)
		{
			IEntitySource src = m_API.GetSelectedEntity(i);
			if (!src || src.GetParent())
				continue;

			if (PieceOfSource(src) >= 0)
				doomed.Insert(src);
		}

		if (doomed.IsEmpty())
		{
			SetHud("Backspace takes the selected pieces of the kit: none is selected");
			return;
		}

		// where they are joined to others: their openings, taken before they are gone
		RefreshWorld();
		array<vector> joints = {};
		foreach (GZ_HoverSocket socket : m_aAll)
		{
			foreach (IEntitySource gone : doomed)
			{
				if (m_aWorld[socket.m_iWorld].m_Src == gone)
				{
					joints.Insert(socket.m_vPos);
					break;
				}
			}
		}

		CloseMenu();
		ClearPick();
		m_API.BeginEntityAction("Entrance snap: remove piece");
		foreach (IEntitySource doomedSrc : doomed)
		{
			m_API.DeleteEntity(doomedSrc);
		}

		m_API.EndEntityAction();
		m_API.ClearEntitySelection();
		int removed = doomed.Count();
		Print(string.Format("GZ_TunnelSnapTool: removed %1 piece(s)", removed));

		RefreshWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		m_bCycling = false;
		GZ_HoverSocket reopened;
		float nearest = 1.0;
		foreach (GZ_HoverSocket open : m_aFrontier)
		{
			foreach (vector joint : joints)
			{
				float distance = vector.Distance(open.m_vPos, joint);
				if (distance < nearest)
				{
					nearest = distance;
					reopened = open;
				}
			}
		}

		if (reopened)
		{
			if (m_bMenuMode)
			{
				OpenMenu(reopened);
				return;
			}
		}

		Redraw();
		ShowHint();
		SetHud(string.Format("Removed %1 piece(s)", removed));
	}

	//------------------------------------------------------------------------------------------------
	//! The types fold away again 1.5 s after the last Up / Down (checked from the mouse events, never per frame)
	protected void CheckTypeRow()
	{
		if (!m_bTypeOpen)
			return;

		if (System.GetTickCount() - m_iTypeOpenTick < 1500)
			return;

		m_bTypeOpen = false;
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! Up / Down: the previous / next TYPE of piece that has anything fitting this open end. The other types are shown on the
	//! strip while this goes on.
	protected void KindStep(int dir)
	{
		if (!SelectedEntry())
			return;

		int group = m_aAssets[m_iAsset].m_iGroup;
		for (int k = 1; k <= GROUP_COUNT; k++)
		{
			int other = (group + dir * k + GROUP_COUNT * 2) % GROUP_COUNT;
			if (other != group && KindPieces(other) > 0)
			{
				m_bTypeOpen = true;
				m_iTypeOpenTick = System.GetTickCount();
				SelectBestInKind(other);
				return;
			}
		}

		SetHud("Only one type of piece fits this open end");
	}

	//------------------------------------------------------------------------------------------------
	//! Left / Right. In the normal tunnel type this steers: the next piece and side that lean further that way (the gentlest turn
	//! first; again = sharper). In every other type there is no turn to steer: it moves along the pieces of the type.
	protected void Steer(int dir)
	{
		GZ_MenuEntry current = SelectedEntry();
		if (!current)
			return;

		if (m_aAssets[m_iAsset].m_iGroup != 0 || !current.m_bSteer)
		{
			PieceStep(dir);
			return;
		}

		int a;
		int s;
		if (!FindSteer(dir, a, s))
		{
			if (dir < 0)
				SetHud("No sharper left turn fits here");
			else
				SetHud("No sharper right turn fits here");

			return;
		}

		SelectVariant(a, s);
	}

	//------------------------------------------------------------------------------------------------
	protected string TurnLabel(float turn)
	{
		if (Math.AbsFloat(turn) > 170)
			return "U";

		if (Math.AbsFloat(turn) < 5)
			return "^";

		int degrees = Math.Round(Math.AbsFloat(turn));
		if (turn > 0)
			return degrees.ToString() + "R";

		return degrees.ToString() + "L";
	}

	//------------------------------------------------------------------------------------------------
	//! The turn levels of the normal tunnel type, left to right: one variant for each distinct turn (the one nearest the current
	//! length, the current one for its own level), same walk / crouch / prone as the current choice. Returns where the current one is.
	protected int SteerLadder(array<int> assets, array<int> sides)
	{
		GZ_MenuEntry current = SelectedEntry();
		if (!current || !current.m_bSteer)
			return -1;

		int group = m_aAssets[m_iAsset].m_iGroup;
		array<float> turns = {};
		array<float> distances = {};
		foreach (int a, GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != group)
				continue;

			foreach (int s, GZ_MenuEntry entry : asset.m_aSides)
			{
				if (!entry.m_bSteer || entry.m_iMove != current.m_iMove)
					continue;

				float distance = Math.AbsFloat(entry.m_fAhead - current.m_fAhead);
				bool isCurrent = a == m_iAsset && s == m_iSide;
				if (isCurrent)
					distance = -1;

				int level = -1;
				for (int i = 0; i < turns.Count(); i++)
				{
					if (Math.AbsFloat(turns[i] - entry.m_fTurn) < 1)
					{
						level = i;
						break;
					}
				}

				if (level >= 0)
				{
					if (distance < distances[level])
					{
						assets.Set(level, a);
						sides.Set(level, s);
						distances.Set(level, distance);
					}

					continue;
				}

				int at = turns.Count();
				while (at > 0 && turns[at - 1] > entry.m_fTurn)
				{
					at--;
				}

				turns.InsertAt(entry.m_fTurn, at);
				distances.InsertAt(distance, at);
				assets.InsertAt(a, at);
				sides.InsertAt(s, at);
			}
		}

		for (int j = 0; j < assets.Count(); j++)
		{
			if (assets[j] == m_iAsset && sides[j] == m_iSide)
				return j;
		}

		return -1;
	}


	//------------------------------------------------------------------------------------------------
	//! Text with a background, drawn once (the old second copy 0.7 px apart showed up as doubled text). Returns its width.
	protected float AddBold(BaseWorld world, float x, float y, string text, int colour, int background)
	{
		m_aRows.Insert(DebugTextScreenSpace.Create(world, text, DebugTextFlags.FACE_CAMERA, x, y, STRIP_TEXT, colour, background));
		return text.Length() * STRIP_CHAR_W + STRIP_PAD;
	}

	//------------------------------------------------------------------------------------------------
	protected void NewRow()
	{
		m_fChipX = STRIP_X;
		m_fChipY += STRIP_ROW_H;
	}

	//------------------------------------------------------------------------------------------------
	//! The name of a row (TYPE, PIECE, ...) in amber
	protected void AddRowLabel(BaseWorld world, string text)
	{
		string padded = " " + text + " ";
		m_fChipX += AddBold(world, m_fChipX, m_fChipY, padded, 0xFFFFC857, 0xE61B1F27) + STRIP_GAP;
	}

	//------------------------------------------------------------------------------------------------
	//! A choice on the strip. state: 0 plain, 1 not available here (dim), 2 the current choice (black)
	protected void AddPill(BaseWorld world, string text, int state)
	{
		string padded = " " + text + " ";
		float width = padded.Length() * STRIP_CHAR_W + STRIP_PAD;
		if (m_fChipX + width > m_fChipLimit && m_fChipX > STRIP_X)
			NewRow();

		int colour = 0xFFD7DEE8;
		int background = 0xE62A303B;
		if (state == 1)
		{
			colour = 0xFF6B7380;
			background = 0xAA1B1F27;
		}
		else if (state == 2)
		{
			colour = 0xFFFFFFFF;
			background = 0xFF000000;
		}

		m_fChipX += AddBold(world, m_fChipX, m_fChipY, padded, colour, background) + STRIP_GAP;
	}

	//------------------------------------------------------------------------------------------------
	//! A key and what it does, like a keycap with a label. state: 0 works now, 1 can't here (dim), 2 the current choice (black)
	protected void AddKeyCap(BaseWorld world, string key, string label, int state)
	{
		string keyText = " " + key + " ";
		string labelText = "";
		if (!label.IsEmpty())
			labelText = " " + label + " ";

		float widthKey = keyText.Length() * STRIP_CHAR_W + STRIP_PAD;
		float widthLabel = labelText.Length() * STRIP_CHAR_W + STRIP_PAD;
		if (m_fChipX + widthKey + widthLabel > m_fChipLimit && m_fChipX > STRIP_X)
			NewRow();

		int keyColour = 0xFFFFFFFF;
		int keyBackground = 0xFF3A4252;
		int labelColour = 0xFFD7DEE8;
		int labelBackground = 0xE61B1F27;
		if (state == 1)
		{
			keyColour = 0xFF6B7380;
			keyBackground = 0xAA262A33;
			labelColour = 0xFF6B7380;
			labelBackground = 0xAA1B1F27;
		}
		else if (state == 2)
		{
			keyBackground = 0xFF000000;
			labelColour = 0xFFFFFFFF;
			labelBackground = 0xFF000000;
		}

		m_fChipX += AddBold(world, m_fChipX, m_fChipY, keyText, keyColour, keyBackground);
		if (!labelText.IsEmpty())
			m_fChipX += AddBold(world, m_fChipX, m_fChipY, labelText, labelColour, labelBackground);

		m_fChipX += STRIP_GAP;
	}

	//------------------------------------------------------------------------------------------------
	protected int AvailState(bool available)
	{
		if (available)
			return 0;

		return 1;
	}

	//------------------------------------------------------------------------------------------------
	//! The strip at the top left, one row per decision, redrawn whenever the state changes (never per frame):
	//!   TYPE     only the chosen type; the other types appear while you navigate with Up / Down
	//!   STEER    (normal tunnel) the turn levels, left to right, Left / Right moves along them
	//!   PIECE    (every other type) the pieces of the type, Left / Right moves along them
	//!   OPTIONS  stance (1 2 3), side (V), up / down (+ -), piece within the type (PgUp / PgDn)       KEYS  the rest
	//! Keycaps are bright when the key does something now, dim when it can't here, black for the current choice.
	protected void DrawMenu()
	{
		m_aRows.Clear();
		BaseWorld world = m_API.GetWorld();
		if (!world)
			return;

		m_fChipLimit = StripLimit();
		if (m_fChipLimit < 500)
			m_fChipLimit = 500;

		m_fChipX = STRIP_X;
		m_fChipY = STRIP_Y;
		int ends = m_aFrontier.Count();
		if (!m_bMenuOpen)
		{
			AddRowLabel(world, "KEYS");
			if (m_bMenuMode)
			{
				AddKeyCap(world, "N", string.Format("first open end (%1 free)", ends), AvailState(ends > 0));
				AddKeyCap(world, "Click", "an open end", AvailState(ends > 0));
				AddKeyCap(world, "Drag / Shift+Click", "opening to opening: path", AvailState(ends > 1));
				if (!m_aPathMade.IsEmpty())
					AddKeyCap(world, "Space", "another path", 2);
				AddKeyCap(world, "Backspace", "remove selected piece", 0);
				AddKeyCap(world, "M", "move a placed piece", 0);
			}
			else
			{
				AddKeyCap(world, "Click", "the opening of the piece to move, then the opening it joins", 0);
				AddKeyCap(world, "M", "back to placing", 0);
			}

			AddKeyCap(world, "Esc", "clear", 0);
			return;
		}

		GZ_Asset chosen = m_aAssets[m_iAsset];
		GZ_MenuEntry current = SelectedEntry();
		int move = 0;
		if (current)
			move = current.m_iMove;

		bool normal = chosen.m_iGroup == 0 && current != null && current.m_bSteer;

		// the pieces of the chosen type, and where the chosen one is among them
		array<int> members = {};
		int at = 0;
		foreach (int i, GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != chosen.m_iGroup)
				continue;

			if (i == m_iAsset)
				at = members.Count();

			members.Insert(i);
		}

		// TYPE: just the chosen one; its siblings only while navigating with Up / Down
		AddRowLabel(world, "TYPE");
		if (m_bTypeOpen)
		{
			for (int g = 0; g < GROUP_COUNT; g++)
			{
				int pieces = KindPieces(g);
				string name = GroupShort(g) + string.Format(" %1", pieces);
				if (pieces == 0)
					AddPill(world, name, 1);
				else if (g == chosen.m_iGroup)
					AddPill(world, name, 2);
				else
					AddPill(world, name, 0);
			}
		}
		else
		{
			int types = 0;
			for (int t = 0; t < GROUP_COUNT; t++)
			{
				if (KindPieces(t) > 0)
					types++;
			}

			AddPill(world, GroupShort(chosen.m_iGroup) + string.Format(" %1", members.Count()), 2);
			AddKeyCap(world, "Up/Down", "other types", AvailState(types > 1));
		}

		NewRow();
		if (normal)
		{
			// STEER: the turn levels, left to right
			array<int> ladderAssets = {};
			array<int> ladderSides = {};
			int here = SteerLadder(ladderAssets, ladderSides);
			AddRowLabel(world, "STEER");
			AddKeyCap(world, "Left/Right", "", 0);
			int from = here - 2;
			if (from < 0)
				from = 0;

			int to = from + 4;
			if (to > ladderAssets.Count() - 1)
				to = ladderAssets.Count() - 1;

			from = to - 4;
			if (from < 0)
				from = 0;

			if (from > 0)
				AddPill(world, "...", 1);

			for (int l = from; l <= to; l++)
			{
				GZ_Asset step = m_aAssets[ladderAssets[l]];
				GZ_MenuEntry stepSide = step.m_aSides[ladderSides[l]];
				int stepState = 0;
				if (l == here)
					stepState = 2;

				AddPill(world, ShortName(step.m_sName) + " " + TurnLabel(stepSide.m_fTurn), stepState);
			}

			if (to < ladderAssets.Count() - 1)
				AddPill(world, "...", 1);

			NewRow();
		}

		// PIECE: the pieces of this type, a window of five round the chosen one. Under STEER too: that row shows one piece per
		// turn only, so a K_Shaft hid the plain K_Straight_4 beside it (user 2026-12-23)
		if (!normal || members.Count() > 1)
		{
			AddRowLabel(world, "PIECE");
			if (normal)
				AddKeyCap(world, "PgUp/PgDn", "", 0);
			else
				AddKeyCap(world, "Left/Right", "", 0);

			int pFrom = at - 2;
			if (pFrom < 0)
				pFrom = 0;

			int pTo = pFrom + 4;
			if (pTo > members.Count() - 1)
				pTo = members.Count() - 1;

			pFrom = pTo - 4;
			if (pFrom < 0)
				pFrom = 0;

			if (pFrom > 0)
				AddPill(world, "...", 1);

			for (int m = pFrom; m <= pTo; m++)
			{
				GZ_Asset item = m_aAssets[members[m]];
				int itemState = 0;
				if (members[m] == m_iAsset)
					itemState = 2;

				AddPill(world, ShortName(item.m_sName) + " " + item.m_sGlyph + string.Format(" x%1", item.m_iPlaced), itemState);
			}

			if (pTo < members.Count() - 1)
				AddPill(world, "...", 1);
		}

		// OPTIONS: stance, side, piece within the type
		NewRow();
		AddRowLabel(world, "OPTIONS");
		int walkers = StanceCount(0);
		int crouchers = StanceCount(1);
		int pronePieces = StanceCount(2);
		int stanceWalk = AvailState(walkers > 0);
		if (walkers > 0 && move == 0)
			stanceWalk = 2;

		int stanceCrouch = AvailState(crouchers > 0);
		if (crouchers > 0 && move == 1)
			stanceCrouch = 2;

		int stanceProne = AvailState(pronePieces > 0);
		if (pronePieces > 0 && move == 2)
			stanceProne = 2;

		AddKeyCap(world, "1", string.Format("walk %1", walkers), stanceWalk);
		AddKeyCap(world, "2", string.Format("crouch %1", crouchers), stanceCrouch);
		AddKeyCap(world, "3", string.Format("prone %1", pronePieces), stanceProne);
		int sides = chosen.m_aSides.Count();
		AddKeyCap(world, "V", string.Format("side %1/%2", m_iSide + 1, sides), AvailState(sides > 1));
		AddKeyCap(world, "+ / -", "up / down", 0);
		AddKeyCap(world, "PgUp/PgDn", string.Format("piece %1/%2", at + 1, members.Count()), AvailState(members.Count() > 1));

		// KEYS: the rest
		NewRow();
		AddRowLabel(world, "KEYS");
		AddKeyCap(world, "Space", "place", AvailState(current != null));
		AddKeyCap(world, "Backspace", "remove selected", 0);
		AddKeyCap(world, "N/B", string.Format("other open end %1", ends), AvailState(ends > 1));
		string overlaps = "shown";
		if (m_bHideOverlaps)
			overlaps = "hidden";

		AddKeyCap(world, "O", "overlaps " + overlaps, 0);
		AddKeyCap(world, "Drag / Shift+Click", "path to another opening", AvailState(ends > 1));
		AddKeyCap(world, "Esc", "close", 0);
	}
}
#endif
