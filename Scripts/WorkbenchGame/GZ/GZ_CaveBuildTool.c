#ifdef WORKBENCH
//! Cave kit of the GZ tool: grow a modular cave by clicking nodes.
//!
//! Nodes are the free joints of the pieces that stand in the world: a room's outlets (red ball = free, blue-grey = plugged) and the free end of a
//! link piece (orange ball). Click a node (or press N / B for the next / previous one): the strip at the top left offers what fits there, with a
//! see-through ghost of the choice in place:
//!   on a room outlet   TYPE Links (10 pieces, bend 1 straight / 2 left / 3 right, joined by end A or B; W walk-through, C crouch, P prone), Mouths (10 ring
//!                      mouthpieces, joined by their room end A only, the far end is a tunnel-kit ring) or Plugs (9)
//!   on a link's end    TYPE Rooms (every room, every outlet, the four quarter turns that are within the residual limit, best first)
//! A link on a plugged outlet replaces the plug (one undo step). After a link the kit goes on to its far end (Chain); a mouthpiece has no far node.
//!
//! The pieces come from the catalog $profile:GZ_CaveCatalog.txt (Docs/blender/caves/cave_catalog_export.py). Pieces without a prefab in the addon are shown
//! dim and cannot be placed. Only pieces that stand directly in the world are nodes (children of a prefab such as TT_CaveTest1 are not).
//!
//! Keys (none of W, V, Q, E, R, X): Left / Right piece, Up / Down type, 1 2 3 bend, Tab or T or PgUp / PgDn side, Space or Enter place, Backspace remove the
//! selected cave pieces, N / B next / previous node, O hide the placements that overlap (default: shown with a warning), Esc close. End (GZ tool) changes kit.

//! The extension point for the wire generator: invoked after every piece the kit builds (IEntitySource src, string pieceName, int kind 0 room 1 link 2 plug)
class GZ_CaveHook
{
	static ref ScriptInvoker s_OnPieceBuilt = new ScriptInvoker();
}

//! A cave piece that stands in the world
class GZ_CaveWorld
{
	IEntitySource m_Src;
	int m_iPiece;
	vector m_vPos;
	float m_fYaw;
	string m_sName;
}

//! A joint of a placed piece: a room outlet (kind 0) or a link socket (kind 1), where it is now
class GZ_CaveNode
{
	int m_iWorld;
	int m_iKind;
	int m_iIndex;		// index in the piece's outlets / sockets
	vector m_vPos;		// the floor point
	vector m_vHeading;	// unit, horizontal: the way out of the room = into the link
	int m_iState;		// 0 free, 1 plugged, 2 joined
	int m_iPlug;		// world index of the plug on it (state 1)
	string m_sTunnel;	// the tunnel piece whose opening sits right on it ("": none)
}

//! A piece of the tunnel kit that stands in the world: the cave kit does not place those, but it must not plug or build over them
class GZ_CaveTunnel
{
	IEntitySource m_Src;
	string m_sName;
	GZ_TunnelPieceDef m_Def;
	ref array<vector> m_aEnds = {};		// its openings, 1 m above the floor
}

//! One way to put a piece on the chosen node
class GZ_CaveEntry
{
	int m_iSide;
	vector m_vPos;
	float m_fYaw;
	float m_fRes;
	float m_fDy;
	bool m_bDyKnown;
	string m_sOverlap;	// "" or what it overlaps
	string m_sLabel;
}

//! A piece of the catalog with all the ways it can be put on the node
class GZ_CaveAsset
{
	int m_iPiece;
	ref array<ref GZ_CaveEntry> m_aSides = {};
}

class GZ_CaveBuildTool : GZ_KitBase
{
	// settings: the GZ tool owns them (attributes on GZ_Tool), Take() copies them here
	protected float m_fPickRadius = 3.0;
	protected float m_fMarkerRadius = 0.6;
	protected bool m_bGhost = true;
	protected bool m_bChain = true;
	protected bool m_bHideOverlaps;
	protected float m_fMaxResidual = 25;
	protected bool m_bFreeYaw;
	protected float m_fYawSign = 1;
	protected bool m_bHook = true;
	protected bool m_bFrontier = true;
	protected bool m_bTaken;
	protected bool m_bToolHide;
	protected int m_iToolSign;

	protected static const int TYPE_LINK = 0;
	protected static const int TYPE_PLUG = 1;
	protected static const int TYPE_ROOM = 2;
	protected static const int TYPE_MOUTH = 3;
	protected static const float JOIN_WITHIN = 0.6;			// two joints this close are one joint
	protected static const float OVERLAP_M2 = 2.0;
	protected static const float TUNNEL_INSIDE = 1.0;		// a tunnel this far inside a piece's footprint is in its way
	protected static const float TUNNEL_REACH = 60;
	protected static const float MARKER_LIFT = 1.0;
	protected static const int HOVER_INTERVAL_MS = 30;
	protected static const int REFRESH_INTERVAL_MS = 1500;
	protected static const int COL_FREE = 0xFFFF3030;
	protected static const int COL_PLUGGED = 0xFF7F8FC8;
	protected static const int COL_LINKEND = 0xFFFF9A20;
	protected static const int COL_HOVER = 0xFFFFFF00;
	protected static const int COL_PICK = 0xFF00FFFF;
	protected static const int COL_GHOST = 0xFFFF55FF;
	protected static const int COL_BAD = 0xFFFF4040;
	protected static const ResourceName GHOST_MATERIAL = "{5E7A9C31D04B82F6}Assets/Tunnels/TT/Data/TT_GhostPreview.emat";
	protected static const float STRIP_X = 20;
	protected static const float STRIP_Y = 88;
	protected static const float STRIP_ROW_H = 26;	// chip boxes render up to ~21 px tall; 19 made the rows grow into each other
	protected static const float STRIP_TEXT = 12;

	protected ref GZ_CaveCatalog m_Catalog;
	protected ref map<string, int> m_Cache = new map<string, int>();
	protected ref array<ref GZ_CaveWorld> m_aWorld = {};
	protected ref array<ref GZ_CaveNode> m_aNodes = {};
	protected ref GZ_TunnelCatalog m_Tunnels;					// the tunnel kit's catalog, only read; null: there is none, tunnels are not seen
	protected ref map<string, int> m_TunnelCache = new map<string, int>();
	protected ref array<ref GZ_CaveTunnel> m_aTunnels = {};
	protected string m_sTunnelNote;
	protected IEntitySource m_PlacedMouth;
	protected int m_iEntityCount = -1;
	protected int m_iLastRefresh;
	protected int m_iLastHover;
	protected int m_iHover = -1;				// index in m_aNodes
	protected string m_sHoverKey;
	protected float m_fMouseX;
	protected float m_fMouseY;
	protected int m_iKeysLogged;
	protected int m_iPressLogged;
	protected bool m_bSignKnown;

	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_Hud;
	// No m_HudBold any more: the old second copy 0.7 px apart showed up as doubled text on high-DPI screens
	protected ref array<ref DebugTextScreenSpace> m_aRows = {};
	protected float m_fChipX;
	protected float m_fChipY;
	protected float m_fChipLimit;

	// the open menu
	protected bool m_bMenuOpen;
	protected int m_iMenuWorld;
	protected int m_iMenuKind;
	protected int m_iMenuIndex;
	protected int m_iMenuPlug = -1;
	protected vector m_vMenuPos;
	protected vector m_vMenuHeading;
	protected ref array<int> m_aTypes = {};
	protected int m_iTypeIdx;
	protected int m_iBend;				// 0 straight, 1 left, 2 right
	protected ref array<ref GZ_CaveAsset> m_aAssets = {};
	protected int m_iAsset;
	protected int m_iSide;
	protected int m_iHidden;
	protected IEntity m_Ghost;
	protected ResourceName m_sGhostPrefab;	// the prefab of m_Ghost, to hand it back to GZ_EditorPark
	protected string m_sLastLink;
	protected string m_sLastPlug;
	protected string m_sLastRoom;
	protected string m_sLastMouth;

	// N / B walk through the nodes
	protected bool m_bCycling;
	protected vector m_vCycleAnchor;
	protected int m_iCycle;
	protected vector m_vLastEnd;

	//------------------------------------------------------------------------------------------------
	//! The settings live in the GZ tool: copy them over (a kit made with new gets no attribute defaults)
	void Take(GZ_Tool tool)
	{
		m_fPickRadius = tool.m_fCavePickRadius;
		m_fMarkerRadius = tool.m_fCaveMarkerRadius;
		m_bGhost = tool.m_bCaveGhost;
		m_bChain = tool.m_bCaveChain;
		m_fMaxResidual = tool.m_fCaveMaxResidual;
		m_bFreeYaw = tool.m_bCaveFreeYaw;
		// Take runs with every event: what the kit changes itself (key O, the rotation sign it reads back from the first piece) is only
		// replaced when the setting in the panel changes
		if (!m_bTaken || tool.m_bCaveHideOverlaps != m_bToolHide)
		{
			m_bHideOverlaps = tool.m_bCaveHideOverlaps;
			m_bToolHide = tool.m_bCaveHideOverlaps;
		}

		if (!m_bTaken || tool.m_iCaveYawSign != m_iToolSign)
		{
			m_fYawSign = 1;
			if (tool.m_iCaveYawSign < 0)
				m_fYawSign = -1;

			m_iToolSign = tool.m_iCaveYawSign;
			m_bSignKnown = false;
		}

		m_bTaken = true;
		m_bHook = tool.m_bCaveHook;
		m_bFrontier = tool.m_bCaveFrontier;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_CaveBuildTool()
	{
		DeleteGhost();
		m_aRows.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		m_iHover = -1;
		m_sHoverKey = "";
		m_iEntityCount = -1;
		m_iLastRefresh = 0;
		// Nothing that needs the world here (the editor activates the tool before its world exists after a script reload); the text, the catalog
		// and the scan come with the first mouse move
		m_Hud = null;
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		GZ_TunnelPlayHook.s_OnPlay.Insert(HideForPlay);
	}

	//------------------------------------------------------------------------------------------------
	protected void HideForPlay()
	{
		OnBeforeUnloadWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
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
		CloseMenu();
		m_Shapes.Clear();
		m_Hud = null;
		m_aNodes.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		CloseMenu();
		m_aWorld.Clear();
		m_aNodes.Clear();
		m_iEntityCount = -1;
	}

	//------------------------------------------------------------------------------------------------
	override void OnLeaveEvent()
	{
		m_iHover = -1;
		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	protected void SetHud(string text)
	{
		if (!EnsureHud())
			return;

		m_Hud.SetText(" " + text + " ");
	}

	//================================================================================================
	// Catalog and world
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected bool LoadCatalog()
	{
		if (m_Catalog && !m_Catalog.m_aPieces.IsEmpty())
			return true;

		m_Cache.Clear();
		GZ_CaveCatalog catalog = new GZ_CaveCatalog();
		if (!catalog.Load())
		{
			SetHud("Cave kit: no catalog ($profile:GZ_CaveCatalog.txt). Run Docs/blender/caves/cave_catalog_export.py, then Reload cave catalog in the tool settings");
			return false;
		}

		m_Catalog = catalog;
		m_TunnelCache.Clear();
		m_Tunnels = new GZ_TunnelCatalog(GZ_TunnelCatalog.KIT_TT);
		if (!m_Tunnels.Load())
		{
			m_Tunnels = null;
			Print("GZ_CaveBuildTool: no tunnel catalog, tunnel pieces are not seen (the tunnel kit measures it on its first use)", LogLevel.WARNING);
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Which piece of the tunnel kit a placed entity is, -1 if none. The cave's own pieces, which that catalog knows as well, do not count
	protected int TunnelOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		if (!ancestor || !m_Tunnels)
			return -1;

		ResourceName keyName = ancestor.GetResourceName();
		string key = keyName;
		if (key.IsEmpty())
			return -1;

		int cached;
		if (m_TunnelCache.Find(key, cached))
			return cached;

		int found = -1;
		if (key.Contains("Prefabs/Tunnels/"))
			found = m_Tunnels.IndexOfPrefab(keyName);

		if (found >= 0)
		{
			string name = m_Tunnels.m_aPieces[found].m_sName;
			if (name.IndexOf("Cave_") == 0 || name.IndexOf("Adapter_Mouth_") == 0)
				found = -1;
		}

		m_TunnelCache.Insert(key, found);
		return found;
	}

	//------------------------------------------------------------------------------------------------
	//! The button in the tool settings
	void ReloadCatalog()
	{
		CloseMenu();
		m_Catalog = null;
		m_Cache.Clear();
		m_iHover = -1;
		m_sHoverKey = "";
		if (LoadCatalog())
			RefreshWorld();

		Redraw();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! Which catalog piece a placed entity was made from (also from a child prefab of one), -1 if none
	protected int PieceOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		if (!ancestor || !m_Catalog)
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
				found = m_Catalog.IndexOfPrefab(ancestorName);

			ancestor = ancestor.GetAncestor();
		}

		if (!key.IsEmpty())
			m_Cache.Insert(key, found);

		return found;
	}

	//------------------------------------------------------------------------------------------------
	//! The cave pieces among the world's entities (only when the entity count changed, or on activation)
	protected void RefreshWorld()
	{
		int started = System.GetTickCount();
		m_aWorld.Clear();
		m_aTunnels.Clear();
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
			{
				int tunnelCode = TunnelOfSource(src);
				if (tunnelCode >= 0)
				{
					GZ_CaveTunnel tunnel = new GZ_CaveTunnel();
					tunnel.m_Src = src;
					tunnel.m_Def = m_Tunnels.m_aPieces[tunnelCode];
					tunnel.m_sName = tunnel.m_Def.m_sName;
					m_aTunnels.Insert(tunnel);
				}

				continue;
			}

			GZ_CaveWorld piece = new GZ_CaveWorld();
			piece.m_Src = src;
			piece.m_iPiece = code;
			piece.m_sName = src.GetName();
			if (piece.m_sName.IsEmpty())
				piece.m_sName = m_Catalog.m_aPieces[code].m_sName;

			m_aWorld.Insert(piece);
		}

		GatherNodes();
		Print(string.Format("GZ_CaveBuildTool: %1 entities scanned, %2 cave pieces, %3 nodes, %4 ms, %5 tunnel pieces", count, m_aWorld.Count(), m_aNodes.Count(), System.GetTickCount() - started, m_aTunnels.Count()));
		CheckTunnels();
	}

	//------------------------------------------------------------------------------------------------
	//! Where cave and tunnel meet and something is wrong: said once per scan in the log, and on the strip while nothing else is
	protected void CheckTunnels()
	{
		m_sTunnelNote = "";
		foreach (GZ_CaveNode node : m_aNodes)
		{
			if (node.m_sTunnel == "")
				continue;

			string where = m_aWorld[node.m_iWorld].m_sName;
			string note;
			if (node.m_iState == 1 && node.m_iPlug >= 0)
				note = string.Format("%1 closes the way from %2 to %3", m_aWorld[node.m_iPlug].m_sName, where, node.m_sTunnel);
			else
				note = string.Format("%1 and %2 are joined without a mouthpiece: there is an open gap round the tunnel's end", where, node.m_sTunnel);

			Print("GZ_CaveBuildTool: " + note + " at " + node.m_vPos.ToString(), LogLevel.WARNING);
			if (m_sTunnelNote == "")
				m_sTunnelNote = "  [" + note + "]";
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The openings of the tunnel pieces as they stand now
	protected void GatherTunnels()
	{
		foreach (GZ_CaveTunnel tunnel : m_aTunnels)
		{
			tunnel.m_aEnds.Clear();
			IEntity entity = m_API.SourceToEntity(tunnel.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			foreach (GZ_TunnelSocketDef socket : tunnel.m_Def.m_aSockets)
			{
				tunnel.m_aEnds.Insert(socket.m_vPos.Multiply4(mat));
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The tunnel piece that has an opening on this floor point, "" if none (a prone ring's point lies 0.4 m above its floor, a standing one's 1 m)
	protected string TunnelAt(vector floorPoint)
	{
		foreach (GZ_CaveTunnel tunnel : m_aTunnels)
		{
			foreach (vector end : tunnel.m_aEnds)
			{
				float above = end[1] - floorPoint[1];
				if (above > -0.5 && above < 1.8 && vector.DistanceXZ(end, floorPoint) < JOIN_WITHIN)
					return tunnel.m_sName;
			}
		}

		return "";
	}

	//------------------------------------------------------------------------------------------------
	//! The mouthpiece placed last, once (the GZ tool hands over to the tunnel kit there)
	IEntitySource TakeMouth()
	{
		IEntitySource mouth = m_PlacedMouth;
		m_PlacedMouth = null;
		return mouth;
	}

	//------------------------------------------------------------------------------------------------
	//! Every joint of every piece as they stand now, and which of them are free, plugged or joined
	protected void GatherNodes()
	{
		m_aNodes.Clear();
		GatherTunnels();
		foreach (GZ_CaveWorld piece : m_aWorld)
		{
			IEntity entity = m_API.SourceToEntity(piece.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			piece.m_vPos = mat[3];
			piece.m_fYaw = GZ_CavePlace.YawOf(mat[2]);
		}

		foreach (int w, GZ_CaveWorld placed : m_aWorld)
		{
			GZ_CavePiece def = m_Catalog.m_aPieces[placed.m_iPiece];
			if (def.m_iKind == GZ_CavePiece.KIND_ROOM)
			{
				foreach (int o, GZ_CaveOutlet outlet : def.m_aOutlets)
				{
					GZ_CaveNode outletNode = new GZ_CaveNode();
					outletNode.m_iWorld = w;
					outletNode.m_iKind = 0;
					outletNode.m_iIndex = o;
					outletNode.m_vPos = placed.m_vPos + GZ_CavePlace.Rot(outlet.m_vFloor, placed.m_fYaw);
					outletNode.m_vHeading = GZ_CavePlace.Rot(outlet.m_vOut, placed.m_fYaw);
					outletNode.m_iPlug = -1;
					m_aNodes.Insert(outletNode);
				}
			}
			else if (def.m_iKind == GZ_CavePiece.KIND_LINK)
			{
				foreach (int s, GZ_CaveSock sock : def.m_aSocks)
				{
					GZ_CaveNode sockNode = new GZ_CaveNode();
					sockNode.m_iWorld = w;
					sockNode.m_iKind = 1;
					sockNode.m_iIndex = s;
					sockNode.m_vPos = placed.m_vPos + GZ_CavePlace.Rot(sock.m_vPos, placed.m_fYaw);
					sockNode.m_vHeading = GZ_CavePlace.Rot(sock.m_vInto, placed.m_fYaw);
					sockNode.m_iPlug = -1;
					m_aNodes.Insert(sockNode);
				}
			}
		}

		// joined: a room outlet and a link socket on the same point; plugged: a plug's origin on an outlet
		foreach (GZ_CaveNode node : m_aNodes)
		{
			foreach (GZ_CaveNode other : m_aNodes)
			{
				if (other.m_iKind == node.m_iKind || other.m_iWorld == node.m_iWorld)
					continue;

				if (vector.Distance(other.m_vPos, node.m_vPos) < JOIN_WITHIN)
					node.m_iState = 2;
			}

			// a mouthpiece has no node of its own (its far end is a kit ring): the room outlet its end A sits on is joined, not free
			if (node.m_iState == 0)
			{
				foreach (int mw, GZ_CaveWorld mouth : m_aWorld)
				{
					GZ_CavePiece mDef = m_Catalog.m_aPieces[mouth.m_iPiece];
					if (mDef.m_iKind != GZ_CavePiece.KIND_MOUTH || mDef.m_aSocks.IsEmpty())
						continue;

					vector mouthA = mouth.m_vPos + GZ_CavePlace.Rot(mDef.m_aSocks[0].m_vPos, mouth.m_fYaw);
					if (vector.Distance(mouthA, node.m_vPos) < JOIN_WITHIN)
						node.m_iState = 2;
				}
			}

			if (node.m_iState != 0)
				continue;

			// a tunnel piece right on it: taken as well, whether or not a plug stands in the way
			node.m_sTunnel = TunnelAt(node.m_vPos);
			if (node.m_sTunnel != "")
				node.m_iState = 2;

			if (node.m_iKind != 0)
				continue;

			foreach (int pw, GZ_CaveWorld plug : m_aWorld)
			{
				if (m_Catalog.m_aPieces[plug.m_iPiece].m_iKind != GZ_CavePiece.KIND_PLUG)
					continue;

				if (vector.Distance(plug.m_vPos, node.m_vPos) < JOIN_WITHIN)
				{
					node.m_iState = 1;
					node.m_iPlug = pw;
				}
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CaveNode MenuNode()
	{
		foreach (GZ_CaveNode node : m_aNodes)
		{
			if (node.m_iWorld == m_iMenuWorld && node.m_iKind == m_iMenuKind && node.m_iIndex == m_iMenuIndex)
				return node;
		}

		return null;
	}

	//================================================================================================
	// Hover, click
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void UpdateHover(float x, float y)
	{
		if (!LoadCatalog())
			return;

		int now = System.GetTickCount();
		if (m_API.GetEditorEntityCount() != m_iEntityCount && now - m_iLastRefresh > REFRESH_INTERVAL_MS)
			RefreshWorld();
		else
			GatherNodes();

		vector traceStart, traceEnd, traceDir;
		m_API.TraceWorldPos(x, y, TraceFlags.WORLD, traceStart, traceEnd, traceDir);
		vector rayEnd = traceStart + traceDir * 2000;
		float reachSq = m_fPickRadius * m_fPickRadius;
		int best = -1;
		float bestScore = 1000000;
		foreach (int i, GZ_CaveNode node : m_aNodes)
		{
			if (node.m_iState == 2)
				continue;

			vector marker = node.m_vPos + Vector(0, MARKER_LIFT, 0);
			float rayDistSq = Math3D.PointLineSegmentDistanceSqr(marker, traceStart, rayEnd);
			if (rayDistSq > reachSq)
				continue;

			float score = Math.Sqrt(rayDistSq) + 0.01 * vector.Distance(traceStart, marker);
			if (score >= bestScore)
				continue;

			best = i;
			bestScore = score;
		}

		m_iHover = best;
		string key = "none";
		if (best >= 0)
			key = string.Format("%1:%2:%3", m_aNodes[best].m_iWorld, m_aNodes[best].m_iKind, m_aNodes[best].m_iIndex);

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
	override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		int flags = buttons;
		m_fMouseX = x;
		m_fMouseY = y;
		if (m_iPressLogged < 3)
		{
			Print("GZ_CaveBuildTool: mouse press, button flags " + flags.ToString() + " (bit 1 = left button)");
			m_iPressLogged++;
		}

		if ((flags & 1) == 0)
			return;

		m_iLastHover = 0;
		UpdateHover(x, y);
		if (m_iHover >= 0)
		{
			m_bCycling = false;
			OpenMenu(m_iHover);
			return;
		}

		// nothing under the cursor: close the menu and select what is there (the default click is replaced while a tool is active)
		if (m_bMenuOpen)
		{
			CloseMenu();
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

	//================================================================================================
	// The menu
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected void OpenMenu(int nodeIndex)
	{
		if (nodeIndex < 0 || nodeIndex >= m_aNodes.Count())
			return;

		CloseMenu();
		GZ_CaveNode node = m_aNodes[nodeIndex];
		if (node.m_sTunnel != "" && node.m_iPlug >= 0 && node.m_iPlug < m_aWorld.Count())
		{
			// nothing can be put here: the tunnel is there already, only the plug has to go
			m_iHover = -1;
			m_sHoverKey = "";
			m_vLastEnd = node.m_vPos;
			m_API.ClearEntitySelection();
			m_API.SetEntitySelection(m_aWorld[node.m_iPlug].m_Src);
			Redraw();
			SetHud(string.Format("%1 closes the way to %2: it is selected, Backspace removes it", m_aWorld[node.m_iPlug].m_sName, node.m_sTunnel));
			return;
		}

		m_iMenuWorld = node.m_iWorld;
		m_iMenuKind = node.m_iKind;
		m_iMenuIndex = node.m_iIndex;
		m_iMenuPlug = node.m_iPlug;
		m_vMenuPos = node.m_vPos;
		m_vMenuHeading = node.m_vHeading;
		m_vLastEnd = node.m_vPos;
		m_aTypes.Clear();
		if (node.m_iKind == 0)
		{
			m_aTypes.Insert(TYPE_LINK);
			m_aTypes.Insert(TYPE_MOUTH);
			m_aTypes.Insert(TYPE_PLUG);
		}
		else
		{
			m_aTypes.Insert(TYPE_ROOM);
		}

		m_iTypeIdx = 0;
		m_iHover = -1;
		m_sHoverKey = "";
		m_bMenuOpen = true;
		BuildAssets();
		SelectInitial();
		Redraw();
		ShowGhost();
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	protected void CloseMenu()
	{
		m_bMenuOpen = false;
		m_aAssets.Clear();
		m_aRows.Clear();
		DeleteGhost();
	}

	//------------------------------------------------------------------------------------------------
	protected int CurrentType()
	{
		if (m_iTypeIdx < 0 || m_iTypeIdx >= m_aTypes.Count())
			return TYPE_LINK;

		return m_aTypes[m_iTypeIdx];
	}

	//------------------------------------------------------------------------------------------------
	protected static string BendName(int bend)
	{
		if (bend == 1)
			return "left";

		if (bend == 2)
			return "right";

		return "straight";
	}

	//------------------------------------------------------------------------------------------------
	//! The quad a piece covers in plan as it would stand: a room's footprint, a link's body between its sockets. False for a plug
	protected bool FootQuad(GZ_CavePiece def, vector pos, float yaw, notnull array<vector> quad)
	{
		if (def.m_iKind == GZ_CavePiece.KIND_ROOM)
		{
			GZ_CavePlace.RectCorners(def.m_fX0, def.m_fZ0, def.m_fX1, def.m_fZ1, pos, yaw, 0, quad);
			return true;
		}

		if ((def.m_iKind == GZ_CavePiece.KIND_LINK || def.m_iKind == GZ_CavePiece.KIND_MOUTH) && def.m_aSocks.Count() >= 2)
		{
			float zA = def.m_aSocks[0].m_vPos[2];
			float zB = def.m_aSocks[1].m_vPos[2];
			GZ_CavePlace.RectCorners(def.m_fX0, Math.Min(zA, zB), def.m_fX1, Math.Max(zA, zB), pos, yaw, 0, quad);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! "" or the name of a placed piece the footprint overlaps by more than OVERLAP_M2 (the piece the new one is joined to is left out)
	protected string OverlapOf(GZ_CavePiece def, vector pos, float yaw, int ignoreWorld)
	{
		array<vector> mine = {};
		if (!FootQuad(def, pos, yaw, mine))
			return "";

		array<vector> theirs = {};
		foreach (int w, GZ_CaveWorld placed : m_aWorld)
		{
			if (w == ignoreWorld)
				continue;

			if (!FootQuad(m_Catalog.m_aPieces[placed.m_iPiece], placed.m_vPos, placed.m_fYaw, theirs))
				continue;

			float area = GZ_CavePlace.OverlapArea(mine, theirs, 0.6);
			if (area > OVERLAP_M2)
				return string.Format("%1 (%2 m2)", placed.m_sName, Math.Round(area));
		}

		return TunnelInside(def, pos, yaw);
	}

	//------------------------------------------------------------------------------------------------
	//! "" or the name of a tunnel piece that runs through where the piece would stand. Tested on the lines between the tunnel's openings: the boxes
	//! of the pieces with lamps are 20 m wide and would always overlap
	protected string TunnelInside(GZ_CavePiece def, vector pos, float yaw)
	{
		float z0 = def.m_fZ0;
		float z1 = def.m_fZ1;
		if (def.m_iKind != GZ_CavePiece.KIND_ROOM)
		{
			z0 = Math.Min(def.m_aSocks[0].m_vPos[2], def.m_aSocks[1].m_vPos[2]);
			z1 = Math.Max(def.m_aSocks[0].m_vPos[2], def.m_aSocks[1].m_vPos[2]);
		}

		foreach (GZ_CaveTunnel tunnel : m_aTunnels)
		{
			if (tunnel.m_aEnds.IsEmpty() || vector.DistanceXZ(tunnel.m_aEnds[0], pos) > TUNNEL_REACH)
				continue;

			vector from = tunnel.m_aEnds[0];
			foreach (vector to : tunnel.m_aEnds)
			{
				for (int step = 0; step <= 4; step++)
				{
					vector at = GZ_CavePlace.Rot(from + (to - from) * (step * 0.25) - pos, -yaw);
					if (at[1] < -2 || at[1] > 6)
						continue;

					if (at[0] > def.m_fX0 + TUNNEL_INSIDE && at[0] < def.m_fX1 - TUNNEL_INSIDE && at[2] > z0 + TUNNEL_INSIDE && at[2] < z1 - TUNNEL_INSIDE)
						return tunnel.m_sName + " (tunnel)";
				}
			}
		}

		return "";
	}

	//------------------------------------------------------------------------------------------------
	//! Y of the room that stands at the other end of the link the menu is on (to say how far the new room's floor is from it); false if there is none
	protected bool OtherRoomY(out float y)
	{
		if (m_iMenuKind != 1)
			return false;

		GZ_CaveNode otherSock;
		foreach (GZ_CaveNode node : m_aNodes)
		{
			if (node.m_iWorld == m_iMenuWorld && node.m_iKind == 1 && node.m_iIndex != m_iMenuIndex)
				otherSock = node;
		}

		if (!otherSock)
			return false;

		foreach (GZ_CaveNode outlet : m_aNodes)
		{
			if (outlet.m_iKind == 0 && vector.Distance(outlet.m_vPos, otherSock.m_vPos) < JOIN_WITHIN)
			{
				y = m_aWorld[outlet.m_iWorld].m_vPos[1];
				return true;
			}
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The pieces of the current type with every way they fit the node, and the pose each way gives
	protected void BuildAssets()
	{
		m_aAssets.Clear();
		m_iHidden = 0;
		m_iAsset = 0;
		m_iSide = 0;
		if (!m_Catalog)
			return;

		int type = CurrentType();
		float otherY;
		bool otherKnown = OtherRoomY(otherY);
		foreach (int p, GZ_CavePiece def : m_Catalog.m_aPieces)
		{
			if (type == TYPE_LINK && def.m_iKind != GZ_CavePiece.KIND_LINK)
				continue;

			if (type == TYPE_PLUG && def.m_iKind != GZ_CavePiece.KIND_PLUG)
				continue;

			if (type == TYPE_ROOM && def.m_iKind != GZ_CavePiece.KIND_ROOM)
				continue;

			if (type == TYPE_MOUTH && def.m_iKind != GZ_CavePiece.KIND_MOUTH)
				continue;

			if (type == TYPE_LINK && def.m_sVariant != BendName(m_iBend))
				continue;

			GZ_CaveAsset asset = new GZ_CaveAsset();
			asset.m_iPiece = p;
			if (type == TYPE_ROOM)
			{
				foreach (int o, GZ_CaveOutlet outlet : def.m_aOutlets)
				{
					for (int step = 0; step < 4; step++)
					{
						vector roomPos;
						float roomYaw;
						float roomRes;
						GZ_CavePlace.AttachRoom(m_vMenuPos, m_vMenuHeading, outlet, step, m_bFreeYaw, roomPos, roomYaw, roomRes);
						if (!m_bFreeYaw && Math.AbsFloat(roomRes) > m_fMaxResidual)
							continue;

						if (m_bFreeYaw && step > 0)
							continue;

						GZ_CaveEntry roomEntry = new GZ_CaveEntry();
						roomEntry.m_iSide = o;
						roomEntry.m_vPos = roomPos;
						roomEntry.m_fYaw = roomYaw;
						roomEntry.m_fRes = roomRes;
						roomEntry.m_sOverlap = OverlapOf(def, roomPos, roomYaw, m_iMenuWorld);
						if (otherKnown)
						{
							roomEntry.m_bDyKnown = true;
							roomEntry.m_fDy = roomPos[1] - otherY;
						}

						roomEntry.m_sLabel = string.Format("outlet %1, turned %2, off by %3 deg", outlet.m_iIndex, Math.Round(roomYaw), roomRes.ToString(-1, 1));
						if (roomEntry.m_sOverlap != "" && m_bHideOverlaps)
						{
							m_iHidden++;
							continue;
						}

						asset.m_aSides.Insert(roomEntry);
					}
				}

				// best fit first
				for (int a = 1; a < asset.m_aSides.Count(); a++)
				{
					GZ_CaveEntry moving = asset.m_aSides[a];
					int b = a - 1;
					while (b >= 0 && Math.AbsFloat(asset.m_aSides[b].m_fRes) > Math.AbsFloat(moving.m_fRes))
					{
						asset.m_aSides[b + 1] = asset.m_aSides[b];
						b--;
					}

					asset.m_aSides[b + 1] = moving;
				}
			}
			else
			{
				foreach (int s, GZ_CaveSock sock : def.m_aSocks)
				{
					// a mouthpiece joins with its room end A only (the far end is a tunnel-kit ring: nothing can be chained there)
					if (type == TYPE_MOUTH && sock.m_sId != "A")
						continue;

					GZ_CaveEntry entry = new GZ_CaveEntry();
					entry.m_iSide = s;
					GZ_CavePlace.AttachSocket(m_vMenuPos, m_vMenuHeading, sock.m_vPos, sock.m_vInto, entry.m_vPos, entry.m_fYaw);
					entry.m_sOverlap = OverlapOf(def, entry.m_vPos, entry.m_fYaw, m_iMenuWorld);
					if (type == TYPE_LINK)
						entry.m_sLabel = "joined by end " + sock.m_sId;
					else if (type == TYPE_MOUTH)
						entry.m_sLabel = "room end on the outlet";
					else
						entry.m_sLabel = "plug";

					if (entry.m_sOverlap != "" && m_bHideOverlaps)
					{
						m_iHidden++;
						continue;
					}

					asset.m_aSides.Insert(entry);
				}
			}

			if (!asset.m_aSides.IsEmpty())
				m_aAssets.Insert(asset);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The piece placed last of this type again if it fits, else the first piece that has a prefab
	protected void SelectInitial()
	{
		m_iAsset = 0;
		m_iSide = 0;
		if (m_aAssets.IsEmpty())
			return;

		string last = m_sLastRoom;
		if (CurrentType() == TYPE_LINK)
			last = m_sLastLink;
		else if (CurrentType() == TYPE_PLUG)
			last = m_sLastPlug;
		else if (CurrentType() == TYPE_MOUTH)
			last = m_sLastMouth;

		int firstUsable = -1;
		foreach (int i, GZ_CaveAsset asset : m_aAssets)
		{
			GZ_CavePiece def = m_Catalog.m_aPieces[asset.m_iPiece];
			if (!def.m_bHasPrefab)
				continue;

			if (firstUsable < 0)
				firstUsable = i;

			if (!last.IsEmpty() && def.m_sName == last)
			{
				m_iAsset = i;
				return;
			}
		}

		if (firstUsable >= 0)
			m_iAsset = firstUsable;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CaveEntry SelectedEntry()
	{
		if (!m_bMenuOpen || m_iAsset < 0 || m_iAsset >= m_aAssets.Count())
			return null;

		GZ_CaveAsset asset = m_aAssets[m_iAsset];
		if (m_iSide < 0 || m_iSide >= asset.m_aSides.Count())
			return null;

		return asset.m_aSides[m_iSide];
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CavePiece SelectedPiece()
	{
		if (!m_bMenuOpen || m_iAsset < 0 || m_iAsset >= m_aAssets.Count())
			return null;

		return m_Catalog.m_aPieces[m_aAssets[m_iAsset].m_iPiece];
	}

	//------------------------------------------------------------------------------------------------
	protected void StepAsset(int dir)
	{
		if (m_aAssets.IsEmpty())
			return;

		m_iAsset = (m_iAsset + dir + m_aAssets.Count()) % m_aAssets.Count();
		m_iSide = 0;
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void StepSide(int dir)
	{
		if (m_aAssets.IsEmpty())
			return;

		int count = m_aAssets[m_iAsset].m_aSides.Count();
		m_iSide = (m_iSide + dir + count) % count;
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void StepType(int dir)
	{
		if (m_aTypes.Count() < 2)
			return;

		m_iTypeIdx = (m_iTypeIdx + dir + m_aTypes.Count()) % m_aTypes.Count();
		BuildAssets();
		SelectInitial();
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void SetBend(int bend)
	{
		if (CurrentType() != TYPE_LINK || bend == m_iBend)
			return;

		string keep;
		GZ_CavePiece current = SelectedPiece();
		if (current)
			keep = current.m_sName;

		m_iBend = bend;
		BuildAssets();
		// the same piece in the other bend: same piece number
		int number = 0;
		if (current)
			number = current.m_iNumber;

		m_iAsset = 0;
		foreach (int i, GZ_CaveAsset asset : m_aAssets)
		{
			if (m_Catalog.m_aPieces[asset.m_iPiece].m_iNumber == number)
				m_iAsset = i;
		}

		m_iSide = 0;
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	protected void Refresh()
	{
		Redraw();
		ShowGhost();
		ShowHint();
	}

	//================================================================================================
	// Ghost, shapes
	//================================================================================================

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
	//! The choice as a see-through copy in the world (a local entity, gone again when the choice changes or the menu closes)
	protected void ShowGhost()
	{
		DeleteGhost();
		if (!m_bGhost)
			return;

		GZ_CaveEntry entry = SelectedEntry();
		GZ_CavePiece def = SelectedPiece();
		if (!entry || !def || !def.m_bHasPrefab)
			return;


		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		params.Transform[0] = GZ_CavePlace.Rot("1 0 0", entry.m_fYaw);
		params.Transform[1] = "0 1 0";
		params.Transform[2] = GZ_CavePlace.Rot("0 0 1", entry.m_fYaw);
		params.Transform[3] = entry.m_vPos;
		m_Ghost = GZ_EditorPark.Take(def.m_sPrefab, m_API.GetWorld(), params);
		m_sGhostPrefab = def.m_sPrefab;
		if (m_Ghost)
			SCR_Global.SetMaterial(m_Ghost, GHOST_MATERIAL, true);
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawQuad(notnull array<vector> quad, int colour, ShapeFlags flags)
	{
		for (int i = 0; i < 4; i++)
		{
			m_Shapes.AddLine(quad[i], quad[(i + 1) % 4], colour, flags);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Redraw()
	{
		m_Shapes.Clear();
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		if (m_bFrontier)
		{
			int shown = 0;
			foreach (GZ_CaveNode node : m_aNodes)
			{
				if (node.m_iState == 2 || shown > 300)
					continue;

				shown++;
				int colour = COL_FREE;
				if (node.m_iState == 1)
					colour = COL_PLUGGED;
				else if (node.m_iKind == 1)
					colour = COL_LINKEND;

				vector marker = node.m_vPos + Vector(0, MARKER_LIFT, 0);
				m_Shapes.AddSphere(marker, m_fMarkerRadius, colour, flags);
				m_Shapes.AddArrow(marker, marker + node.m_vHeading * 2.5, 0, colour, flags);
			}
		}

		if (m_bMenuOpen)
		{
			vector menuMarker = m_vMenuPos + Vector(0, MARKER_LIFT, 0);
			m_Shapes.AddSphere(menuMarker, m_fMarkerRadius * 1.5, COL_PICK, flags);
			m_Shapes.AddArrow(menuMarker, menuMarker + m_vMenuHeading * 4, 0, COL_PICK, flags);
			GZ_CaveEntry entry = SelectedEntry();
			GZ_CavePiece def = SelectedPiece();
			if (entry && def)
			{
				array<vector> quad = {};
				if (FootQuad(def, entry.m_vPos, entry.m_fYaw, quad))
				{
					int outline = COL_GHOST;
					if (entry.m_sOverlap != "")
						outline = COL_BAD;

					for (int k = 0; k < 4; k++)
					{
						quad[k] = quad[k] + Vector(0, 0.3, 0);
					}

					DrawQuad(quad, outline, flags);
				}
			}
		}

		if (m_iHover >= 0 && m_iHover < m_aNodes.Count())
		{
			GZ_CaveNode hovered = m_aNodes[m_iHover];
			vector hoverMarker = hovered.m_vPos + Vector(0, MARKER_LIFT, 0);
			m_Shapes.AddSphere(hoverMarker, m_fMarkerRadius * 1.4, COL_HOVER, flags);
			m_Shapes.AddArrow(hoverMarker, hoverMarker + hovered.m_vHeading * 4, 0, COL_HOVER, flags);
		}
	}

	//================================================================================================
	// Placing, removing
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! Which way does the editor turn an entity for a yaw? Read it back from the piece just placed (the same check the tunnel kit makes). A piece that is off
	//! by anything but the mirror image says nothing about the sign
	protected void CheckYawSign(IEntitySource src, float yaw)
	{
		IEntity entity = m_API.SourceToEntity(src);
		if (!entity)
			return;

		vector mat[4];
		entity.GetWorldTransform(mat);
		float actual = GZ_CavePlace.YawOf(mat[2]);
		float turned = Math.AbsFloat(GZ_CavePlace.Wrap(yaw));
		if (Math.AbsFloat(GZ_CavePlace.Wrap(actual - yaw)) <= 2)
		{
			if (turned > 5 && turned < 175)
				m_bSignKnown = true;

			return;
		}

		if (m_bSignKnown || turned < 5 || turned > 175 || Math.AbsFloat(GZ_CavePlace.Wrap(actual + yaw)) > 2)
		{
			Print(string.Format("GZ_CaveBuildTool: the piece stands at yaw %1, not the %2 asked for (sign known: %3)", Math.Round(actual), Math.Round(yaw), m_bSignKnown), LogLevel.WARNING);
			return;
		}

		m_fYawSign = -m_fYawSign;
		m_bSignKnown = true;
		Print("GZ_CaveBuildTool: the editor turns the other way: redoing the rotation with sign " + m_fYawSign.ToString(), LogLevel.WARNING);
		m_API.BeginEntityAction("Cave kit (rotation fix)");
		m_API.SetVariableValue(src, null, "angleY", (yaw * m_fYawSign).ToString());
		m_API.EndEntityAction();
	}

	//------------------------------------------------------------------------------------------------
	//! The extension point for the wire generator
	protected void OnPieceBuilt(IEntitySource src, GZ_CavePiece def)
	{
		Print(string.Format("GZ_CaveBuildTool: built %1 (kind %2, hook %3)", def.m_sName, def.m_iKind, m_bHook));
		if (m_bHook)
			GZ_CaveHook.s_OnPieceBuilt.Invoke(src, def.m_sName, def.m_iKind);
	}

	//------------------------------------------------------------------------------------------------
	protected void PlaceSelected()
	{
		GZ_CaveEntry entry = SelectedEntry();
		GZ_CavePiece def = SelectedPiece();
		if (!entry || !def)
			return;

		if (!def.m_bHasPrefab)
		{
			SetHud(def.m_sName + " is not installed yet (no prefab in the addon)");
			return;
		}

		int type = CurrentType();
		int menuWorld = m_iMenuWorld;
		int menuKind = m_iMenuKind;
		int menuIndex = m_iMenuIndex;
		// a plug on the outlet goes (a link or another plug takes its place, in the same undo step)
		IEntitySource oldPlug;
		if (m_iMenuPlug >= 0 && m_iMenuPlug < m_aWorld.Count())
			oldPlug = m_aWorld[m_iMenuPlug].m_Src;

		string menuName = m_aWorld[menuWorld].m_sName;
		if (type == TYPE_LINK)
			m_sLastLink = def.m_sName;
		else if (type == TYPE_PLUG)
			m_sLastPlug = def.m_sName;
		else if (type == TYPE_MOUTH)
			m_sLastMouth = def.m_sName;
		else
			m_sLastRoom = def.m_sName;

		// Chain must know which socket was used; CloseMenu() destroys the entry list.
		int usedSocket = entry.m_iSide;
		string usedSocketId = usedSocket.ToString();
		if (type == TYPE_LINK && usedSocket >= 0 && usedSocket < def.m_aSocks.Count())
			usedSocketId = def.m_aSocks[usedSocket].m_sId;
		vector jointPos = m_vMenuPos;

		CloseMenu();
		m_API.BeginEntityAction("Cave kit: add piece");
		if (oldPlug)
			m_API.DeleteEntity(oldPlug);

		IEntitySource src = m_API.CreateEntity(def.m_sPrefab, "", m_API.GetCurrentEntityLayerId(), null, entry.m_vPos, Vector(0, entry.m_fYaw * m_fYawSign, 0));
		m_API.EndEntityAction();
		if (!src)
		{
			SetHud("Could not create " + def.m_sName);
			Print("GZ_CaveBuildTool: CreateEntity failed for " + def.m_sPrefab, LogLevel.WARNING);
			Redraw();
			return;
		}

		CheckYawSign(src, entry.m_fYaw);
		m_API.SetEntitySelection(src);
		Print(string.Format("GZ_CaveBuildTool: placed %1 (%2) on %3, %4 %5", def.m_sName, entry.m_sLabel, menuName, menuKind, menuIndex));
		OnPieceBuilt(src, def);
		RefreshWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		m_bCycling = false;
		if (type == TYPE_MOUTH && m_bChain)
			m_PlacedMouth = src;

		// a link: go on to its far end, never back to the socket just used
		if (type == TYPE_LINK && m_bChain)
		{
			int added = -1;
			foreach (int w, GZ_CaveWorld piece : m_aWorld)
			{
				if (piece.m_Src == src)
					added = w;
			}

			if (added < 0)
			{
				Print("GZ_CaveBuildTool: chain could not find the placed link after RefreshWorld", LogLevel.WARNING);
			}
			else if (usedSocket < 0 || usedSocket >= def.m_aSocks.Count() || def.m_aSocks.Count() != 2)
			{
				Print(string.Format("GZ_CaveBuildTool: chain skipped for %1: used socket %2, socket count %3", def.m_sName, usedSocket, def.m_aSocks.Count()), LogLevel.WARNING);
			}
			else
			{
				int usedNode = -1;
				int farNode = -1;
				foreach (int n, GZ_CaveNode node : m_aNodes)
				{
					if (node.m_iWorld != added || node.m_iKind != 1)
						continue;

					if (node.m_iIndex == usedSocket)
						usedNode = n;
					else if (node.m_iState == 0 && farNode < 0)
						farNode = n;
				}

				if (usedNode >= 0)
				{
					GZ_CaveNode used = m_aNodes[usedNode];
					float jointError = vector.Distance(used.m_vPos, jointPos);
					Print(string.Format("GZ_CaveBuildTool: chain %1 used socket %2, state %3, joint error %4 m", def.m_sName, usedSocketId, used.m_iState, jointError));
					if (used.m_iState != 2)
						Print(string.Format("GZ_CaveBuildTool: chain used socket %1 is not marked joined; joint error %2 m", usedSocketId, jointError), LogLevel.WARNING);
				}
				else
				{
					Print(string.Format("GZ_CaveBuildTool: chain could not find used socket %1 on %2", usedSocketId, def.m_sName), LogLevel.WARNING);
				}

				if (farNode >= 0)
				{
					string farSocketId = def.m_aSocks[m_aNodes[farNode].m_iIndex].m_sId;
					Print(string.Format("GZ_CaveBuildTool: chain %1: %2 -> %3", def.m_sName, usedSocketId, farSocketId));
					OpenMenu(farNode);
					return;
				}
			}
		}

		Redraw();
		SetHud(string.Format("Placed %1. Click a node, or N for the next one", def.ShortName()));
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! Backspace: the selected pieces of the kit go; their joints come free again
	protected void RemoveSelected()
	{
		if (!m_Catalog)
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
			SetHud("Backspace takes the selected cave pieces: none is selected");
			return;
		}

		CloseMenu();
		m_API.BeginEntityAction("Cave kit: remove piece");
		foreach (IEntitySource doomedSrc : doomed)
		{
			m_API.DeleteEntity(doomedSrc);
		}

		m_API.EndEntityAction();
		m_API.ClearEntitySelection();
		Print(string.Format("GZ_CaveBuildTool: removed %1 piece(s)", doomed.Count()));
		RefreshWorld();
		m_iHover = -1;
		m_sHoverKey = "";
		Redraw();
		SetHud(string.Format("Removed %1 piece(s)", doomed.Count()));
		ShowHint();
	}

	//------------------------------------------------------------------------------------------------
	//! N / B: the next / previous free node, nearest first from where the walk began
	protected void JumpNode(int dir)
	{
		if (!LoadCatalog())
			return;

		GatherNodes();
		if (!m_bCycling)
		{
			vector traceStart, traceEnd, traceDir;
			vector anchor = m_vLastEnd;
			if (m_API.TraceWorldPos(m_fMouseX, m_fMouseY, TraceFlags.WORLD, traceStart, traceEnd, traceDir))
				anchor = traceStart + traceDir * 30;		// a point ahead of the camera, along the cursor

			if (m_bMenuOpen)
				anchor = m_vMenuPos;

			m_vCycleAnchor = anchor;
			m_iCycle = -1;
			if (dir < 0)
				m_iCycle = 0;

			m_bCycling = true;
		}

		array<int> order = {};
		foreach (int n, GZ_CaveNode node : m_aNodes)
		{
			if (node.m_iState == 2)
				continue;

			// insertion by distance from the anchor
			int at = order.Count();
			float mine = vector.Distance(node.m_vPos, m_vCycleAnchor);
			while (at > 0 && vector.Distance(m_aNodes[order[at - 1]].m_vPos, m_vCycleAnchor) > mine)
			{
				at--;
			}

			order.InsertAt(n, at);
		}

		if (order.IsEmpty())
		{
			SetHud("No free node in the world");
			return;
		}

		m_iCycle = (m_iCycle + dir + order.Count()) % order.Count();
		int target = order[m_iCycle];
		OpenMenu(target);		// OpenMenu leaves m_bCycling as it is: the next N goes on from the same anchor
	}

	//================================================================================================
	// Keys and the strip
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		// the first keys that reach the tool are logged, to see which ones the editor keeps for itself
		if (m_iKeysLogged < 60 && !isAutoRepeat)
		{
			m_iKeysLogged++;
			int code = key;
			Print(string.Format("GZ_CaveBuildTool: key %1 (ctrl %2, alt %3, shift %4)", code, GetModifierKeyState(ModifierKey.CONTROL), GetModifierKeyState(ModifierKey.ALT), GetModifierKeyState(ModifierKey.SHIFT)));
		}

		if (key == KeyCode.KC_N)
		{
			JumpNode(1);
			return;
		}

		if (key == KeyCode.KC_B)
		{
			JumpNode(-1);
			return;
		}

		if (key == KeyCode.KC_BACK || key == KeyCode.KC_DELETE)
		{
			RemoveSelected();
			return;
		}

		if (key == KeyCode.KC_O)
		{
			m_bHideOverlaps = !m_bHideOverlaps;
			if (m_bMenuOpen)
			{
				BuildAssets();
				SelectInitial();
				Refresh();
			}
			else
			{
				ShowHint();
			}

			return;
		}

		if (m_bMenuOpen)
		{
			if (key == KeyCode.KC_LEFT)
				StepAsset(-1);
			else if (key == KeyCode.KC_RIGHT)
				StepAsset(1);
			else if (key == KeyCode.KC_UP)
				StepType(-1);
			else if (key == KeyCode.KC_DOWN)
				StepType(1);
			else if (key == KeyCode.KC_TAB || key == KeyCode.KC_T || key == KeyCode.KC_NEXT)
				StepSide(1);
			else if (key == KeyCode.KC_PRIOR)
				StepSide(-1);
			else if (key == KeyCode.KC_1)
				SetBend(0);
			else if (key == KeyCode.KC_2)
				SetBend(1);
			else if (key == KeyCode.KC_3)
				SetBend(2);
			else if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
				PlaceSelected();
			else if (key == KeyCode.KC_ESCAPE)
			{
				CloseMenu();
				m_bCycling = false;
				Redraw();
				ShowHint();
			}

			return;
		}

		if (key == KeyCode.KC_ESCAPE)
		{
			m_bCycling = false;
			m_API.ClearEntitySelection();
		}
	}

	//------------------------------------------------------------------------------------------------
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
	protected void AddRowLabel(BaseWorld world, string text)
	{
		string padded = " " + text + " ";
		m_fChipX += AddBold(world, m_fChipX, m_fChipY, padded, 0xFFFFC857, 0xE61B1F27) + STRIP_GAP;
	}

	//------------------------------------------------------------------------------------------------
	//! state: 0 plain, 1 not available (dim), 2 the current choice (black)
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

		m_fChipX += AddBold(world, m_fChipX, m_fChipY, keyText, keyColour, keyBackground);
		if (!labelText.IsEmpty())
			m_fChipX += AddBold(world, m_fChipX, m_fChipY, labelText, labelColour, labelBackground);

		m_fChipX += STRIP_GAP;
	}

	//------------------------------------------------------------------------------------------------
	protected string TypeName(int type)
	{
		if (type == TYPE_LINK)
			return "Links";

		if (type == TYPE_PLUG)
			return "Plugs";

		if (type == TYPE_MOUTH)
			return "Mouths";

		return "Rooms";
	}

	//------------------------------------------------------------------------------------------------
	//! The strip at the top left, redrawn whenever the state changes (never per frame): TYPE, PIECE, BEND (links), SIDE, KEYS
	protected void DrawMenu()
	{
		m_aRows.Clear();
		if (!m_API)
			return;

		BaseWorld world = m_API.GetWorld();
		if (!world)
			return;

		m_fChipLimit = StripLimit();
		if (m_fChipLimit < 500)
			m_fChipLimit = 500;

		m_fChipX = STRIP_X;
		m_fChipY = STRIP_Y;
		if (m_bMenuOpen)
		{
			AddRowLabel(world, "TYPE");
			foreach (int t, int typeCode : m_aTypes)
			{
				int typeState = 0;
				if (t == m_iTypeIdx)
					typeState = 2;

				AddPill(world, TypeName(typeCode), typeState);
			}

			NewRow();
			AddRowLabel(world, "PIECE");
			if (m_aAssets.IsEmpty())
			{
				AddPill(world, "nothing fits here", 1);
			}

			foreach (int a, GZ_CaveAsset asset : m_aAssets)
			{
				GZ_CavePiece def = m_Catalog.m_aPieces[asset.m_iPiece];
				string text = def.ShortName();
				if (def.m_iKind == GZ_CavePiece.KIND_LINK)
					text = text + " " + def.ClassLetter();

				if (def.m_iKind == GZ_CavePiece.KIND_ROOM)
				{
					int sideCount = asset.m_aSides.Count();
					text = text + " (" + sideCount.ToString() + ")";
				}

				int state = 0;
				if (!def.m_bHasPrefab)
					state = 1;

				if (a == m_iAsset)
					state = 2;

				AddPill(world, text, state);
			}

			if (CurrentType() == TYPE_LINK)
			{
				NewRow();
				AddRowLabel(world, "BEND");
				for (int bend = 0; bend < 3; bend++)
				{
					int bendState = 0;
					if (bend == m_iBend)
						bendState = 2;

					int bendKey = bend + 1;
					AddPill(world, bendKey.ToString() + " " + BendName(bend), bendState);
				}
			}

			if (m_iAsset >= 0 && m_iAsset < m_aAssets.Count())
			{
				NewRow();
				AddRowLabel(world, "SIDE");
				GZ_CaveAsset current = m_aAssets[m_iAsset];
				foreach (int s, GZ_CaveEntry side : current.m_aSides)
				{
					int sideState = 0;
					if (s == m_iSide)
						sideState = 2;

					AddPill(world, side.m_sLabel, sideState);
				}
			}
		}
		else
		{
			AddRowLabel(world, "NODES");
			AddPill(world, "red = free outlet", 0);
			AddPill(world, "blue-grey = plugged outlet", 0);
			AddPill(world, "orange = free link end", 0);
		}

		NewRow();
		AddRowLabel(world, "KEYS");
		int menuState = 1;
		if (m_bMenuOpen)
			menuState = 0;

		AddKeyCap(world, "click", "node", 0);
		AddKeyCap(world, "N / B", "next / previous node", 0);
		AddKeyCap(world, "Left Right", "piece", menuState);
		AddKeyCap(world, "Up Down", "type", menuState);
		AddKeyCap(world, "1 2 3", "bend", menuState);
		AddKeyCap(world, "Tab / PgUp PgDn", "side", menuState);
		AddKeyCap(world, "Space", "place", menuState);
		AddKeyCap(world, "Backspace", "remove selected", 0);
		AddKeyCap(world, "O", "overlaps", 0);
		AddKeyCap(world, "Esc", "close", menuState);
	}

	//------------------------------------------------------------------------------------------------
	protected void ShowHint()
	{
		DrawMenu();
		if (m_bMenuOpen)
		{
			GZ_CaveEntry chosen = SelectedEntry();
			GZ_CavePiece def = SelectedPiece();
			if (!chosen || !def)
			{
				if (m_iHidden > 0)
					SetHud(string.Format("Everything that fits here would overlap (%1 hidden): O shows them", m_iHidden));
				else
					SetHud("Nothing in the catalog fits this node (rooms: no outlet within " + m_fMaxResidual.ToString(-1, 0) + " degrees of a quarter turn)");

				return;
			}

			string text = TypeName(CurrentType()) + ": " + def.ShortName();
			if (def.m_iKind == GZ_CavePiece.KIND_LINK)
			{
				string classText = "crouch / prone only";
				if (def.m_sClasses.Contains("S"))
					classText = "walk-through";

				text = text + " " + def.m_sVariant + " (" + classText + ", routes " + def.m_sClasses + "), " + chosen.m_sLabel;
			}
			else if (def.m_iKind == GZ_CavePiece.KIND_MOUTH)
			{
				text = text + " (ring " + def.m_sVariant + "), " + chosen.m_sLabel + ", its far end is a tunnel opening: the tunnel kit goes on there";
			}
			else
			{
				text = text + ", " + chosen.m_sLabel;
			}

			if (def.m_iKind == GZ_CavePiece.KIND_ROOM && chosen.m_bDyKnown)
				text = text + string.Format(", floor %1 m against the room at the other end", chosen.m_fDy.ToString(-1, 2));

			if (m_iMenuPlug >= 0 && CurrentType() != TYPE_PLUG)
				text = text + ", replaces the plug";

			if (!def.m_bHasPrefab)
				text = text + "  [NOT INSTALLED: no prefab in the addon yet]";

			if (chosen.m_sOverlap != "")
				text = "WARNING overlaps " + chosen.m_sOverlap + ": " + text;

			SetHud(text);
			return;
		}

		if (!m_Catalog)
		{
			SetHud("Cave kit: no catalog yet (Reload cave catalog in the tool settings)");
			return;
		}

		if (m_iHover >= 0 && m_iHover < m_aNodes.Count())
		{
			GZ_CaveNode over = m_aNodes[m_iHover];
			string where = m_aWorld[over.m_iWorld].m_sName;
			if (over.m_sTunnel != "" && over.m_iPlug >= 0 && over.m_iPlug < m_aWorld.Count())
				SetHud(string.Format("Cave kit: %1 closes the way to %2, click to select it", m_aWorld[over.m_iPlug].m_sName, over.m_sTunnel));
			else if (over.m_iKind == 0)
				SetHud(string.Format("Cave kit: click to put a link, a mouth or a plug on outlet %1 of %2", m_Catalog.m_aPieces[m_aWorld[over.m_iWorld].m_iPiece].m_aOutlets[over.m_iIndex].m_iIndex, where));
			else
				SetHud("Cave kit: click to put a room on the free end of " + where);

			return;
		}

		SetHud(string.Format("Cave kit: %1 cave pieces in the world, click a node (the balls) or press N", m_aWorld.Count()) + m_sTunnelNote);
	}
}
#endif
