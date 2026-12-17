#ifdef WORKBENCH
//! The one tool for everything we build in the world editor: canal pieces, tunnel and cave pieces, dirt walls.
//!
//! Which kit answers follows the asset: select a piece (or click one) and the kit of that piece takes over, with its
//! own keys, ghost and strip. Home goes to the next kit by hand. Each kit is the former tool of its own, unchanged:
//! Canal (hover), Entrance Snap (hover), Dirt wall (place). Their settings are listed below by kit.
[WorkbenchToolAttribute(name: "GZ", description: "Canal, tunnel and dirt wall pieces in one tool: the kit follows the selected or clicked piece, Home switches the kit by hand. Keys are shown on each kit's strip.", awesomeFontCode: 0xF0AD)]
class GZ_Tool : WorldEditorTool
{
	[Attribute("0.45", UIWidgets.EditBox, "How close, in metres, the cursor has to pass to an open end to pick it", category: "Canal")]
	float m_fCanalPickRadius;

	[Attribute("0.07", UIWidgets.EditBox, "Radius of the balls on the open ends, metres", category: "Canal")]
	float m_fCanalMarkerRadius;

	[Attribute("1", UIWidgets.CheckBox, "Follow the ground: each piece is pitched so its far end lands on the terrain. Off: pieces stay level", category: "Canal")]
	bool m_bCanalFollowGround;

	[Attribute("8", UIWidgets.EditBox, "Steepest slope a piece is pitched to, degrees", category: "Canal")]
	float m_fCanalMaxSlope;

	[Attribute("1", UIWidgets.CheckBox, "After placing a piece go on to its open end straight away", category: "Canal")]
	bool m_bCanalChain;

	[Attribute("1", UIWidgets.CheckBox, "Lay the water: a river along the pieces of every canal the tool changes. M lays it for all canals at once", category: "Canal")]
	bool m_bCanalWater;

	[Attribute("0.5", UIWidgets.EditBox, "Flow arrows: ground that falls or rises less than this, centimetres per metre, counts as level (blue). Green falls, red rises", category: "Canal")]
	float m_fCanalLevelWithin;

	[Attribute("1.5", UIWidgets.EditBox, "L, shape the ground: the most any place may be cut or filled, metres. Needs more: nothing is changed", category: "Canal")]
	float m_fCanalDeepestCut;

	[Attribute("0.03", UIWidgets.EditBox, "Connecting two ends: the most one joint of the run may be off, metres", category: "Canal - Connect")]
	float m_fCanalPathGap;

	[Attribute("0.12", UIWidgets.EditBox, "Connecting two ends: the most one piece of the run may run into the next, metres. Overlaps hide, gaps don't", category: "Canal - Connect")]
	float m_fCanalPathOverlap;

	[Attribute("1.5", UIWidgets.EditBox, "Connecting two ends: the most one joint of the run may be off, degrees", category: "Canal - Connect")]
	float m_fCanalPathWedge;

	[Attribute("2.5", UIWidgets.EditBox, "How close, in metres, the cursor ray has to pass to an opening to pick it", category: "Tunnel - Snap")]
	float m_fTunnelPickRadius;

	[Attribute("0.35", UIWidgets.EditBox, "Radius of the opening markers, metres", category: "Tunnel - Snap")]
	float m_fTunnelMarkerRadius;

	[Attribute("1", UIWidgets.CheckBox, "Draw a ghost box of the moving piece where it would end up", category: "Tunnel - Snap")]
	bool m_bTunnelGhost;

	[Attribute("1", UIWidgets.CheckBox, "After placing a piece, go on to the next open end straight away: the new piece's free opening that keeps the heading best, else the nearest other open end. A corridor grows with one key press per piece", category: "Tunnel - Maze")]
	bool m_bTunnelChain;

	[Attribute("0", UIWidgets.CheckBox, "Hide the pieces that would overlap a placed piece. Off (default): they stay selectable, with a warning. The test uses boxes in plan and height, so curves and rooms give false alarms; key O switches this", category: "Tunnel - Maze")]
	bool m_bTunnelHideOverlaps;

	[Attribute("1", UIWidgets.CheckBox, "Mark every free opening in the world with a small orange ball, so the open ends of the maze are easy to find", category: "Tunnel - Maze")]
	bool m_bTunnelFrontier;

	[Attribute("0.12", UIWidgets.EditBox, "Path between two openings: neither piece moves, what the path misses by is spread over its joints. The most one joint may be off, in metres (the step in height: half of it). Smaller is cleaner and found less often", category: "Tunnel - Path")]
	float m_fTunnelPathGap;

	[Attribute("6000", UIWidgets.EditBox, "Path: how many partial paths are tried before giving up (three attempts). More finds more, and takes longer", category: "Tunnel - Path")]
	int m_iTunnelPathNodes;

	[Attribute("1", UIWidgets.CheckBox, "Shift+click path: prefer to stay under the ground between the two ends", category: "Tunnel - Path")]
	bool m_bTunnelPathUnderground;

	[Attribute("0.5", UIWidgets.EditBox, "How far a piece runs into the one before it, metres (the generator's joint overlap)", category: "Dirt wall")]
	float m_fWallOverlap;

	[Attribute("0.5", UIWidgets.EditBox, "How far a wall runs into a gate (and a gate into a wall), metres: the gates end in the same rounded nose as the wall halves, so the joint overlap fits", category: "Dirt wall")]
	float m_fWallGateOverlap;

	[Attribute("5", UIWidgets.EditBox, "Turning toward the cursor snaps to steps of this many degrees, 0 = free", category: "Dirt wall")]
	float m_fWallAngleStep;

	[Attribute("7", UIWidgets.EditBox, "Within this many degrees of straight on the chain runs straight", category: "Dirt wall")]
	float m_fWallStraightSnap;

	[Attribute("1.5", UIWidgets.EditBox, "The chain only turns when the cursor is this far from the end of the last piece, metres", category: "Dirt wall")]
	float m_fWallAimDistance;

	[Attribute("0", UIWidgets.EditBox, "Pieces sit this much deeper than the lowest ground under them, metres", category: "Dirt wall")]
	float m_fWallSink;

	[Attribute("1.2", UIWidgets.EditBox, "How close, in metres, the cursor ray has to pass to a free wall end to pick it", category: "Dirt wall")]
	float m_fWallPickRadius;

	[Attribute("0.15", UIWidgets.EditBox, "Wall run: the most every joint may run further in or out than the joint overlap to make the pieces fit, metres. Larger fits more lengths with the pieces you chose, smaller keeps the joints as the generator makes them", category: "Dirt wall")]
	float m_fWallFitSlack;

	[Attribute("1", UIWidgets.CheckBox, "Mark the free wall ends near the cursor with orange balls (the ends a run can start from or stop at)", category: "Dirt wall")]
	bool m_bWallNodes;

	protected static const int KIT_CANAL = 0;
	protected static const int KIT_TUNNEL = 1;
	protected static const int KIT_WALL = 2;
	protected static const int KIT_COUNT = 3;

	protected ref GZ_CanalTool m_Canal = new GZ_CanalTool();
	protected ref GZ_TunnelSnapTool m_Tunnel = new GZ_TunnelSnapTool();
	protected ref GZ_DirtWallTool m_Wall = new GZ_DirtWallTool();
	protected int m_iKit = KIT_CANAL;
	protected IEntitySource m_LastSelected;
	protected bool m_bActive;
	protected bool m_bStarted;		// the kit has been activated (that waits for the first event: the world exists by then)

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Rebuild TT catalog")]
	protected void ButtonRebuildTT()
	{
		Start();
		m_Tunnel.ButtonRebuildTT();
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_KitBase Kit(int kit)
	{
		if (kit == KIT_TUNNEL)
			return m_Tunnel;

		if (kit == KIT_WALL)
			return m_Wall;

		return m_Canal;
	}

	//------------------------------------------------------------------------------------------------
	protected static string KitName(int kit)
	{
		if (kit == KIT_TUNNEL)
			return "Tunnel";

		if (kit == KIT_WALL)
			return "Dirt wall";

		return "Canal";
	}

	//------------------------------------------------------------------------------------------------
	//! Hands the editor API and the settings to the kits (the settings are this tool's; the kits only read them)
	protected void Prepare()
	{
		m_Canal.m_API = m_API;
		m_Tunnel.m_API = m_API;
		m_Wall.m_API = m_API;
		m_Canal.Take(this);
		m_Tunnel.Take(this);
		m_Wall.Take(this);
	}

	//------------------------------------------------------------------------------------------------
	//! The kit a placed entity belongs to by the prefab it was made from, -1 for anything else
	protected int KitOfSource(IEntitySource src)
	{
		while (src && src.GetParent())
			src = src.GetParent();

		if (!src)
			return -1;

		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor; depth++)
		{
			string path = ancestor.GetResourceName();
			path.ToLower();
			if (path.Contains("/structures/irrigation/canal/"))
				return KIT_CANAL;

			if (path.Contains("/structures/dirtwall_01/"))
				return KIT_WALL;

			if (path.Contains("/prefabs/tunnels/"))
				return KIT_TUNNEL;

			ancestor = ancestor.GetAncestor();
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	protected void SwitchKit(int kit)
	{
		if (kit == m_iKit || kit < 0 || kit >= KIT_COUNT)
			return;

		Prepare();
		Kit(m_iKit).OnDeActivate();
		m_iKit = kit;
		Kit(m_iKit).OnActivate();
		Print("GZ tool: " + KitName(m_iKit));
	}

	//------------------------------------------------------------------------------------------------
	//! A new selection of a piece of another kit switches to that kit (not on every event: Home may have chosen another)
	protected void WatchSelection()
	{
		IEntitySource current;
		if (m_API.GetSelectedEntitiesCount() > 0)
			current = m_API.GetSelectedEntity(0);

		if (current == m_LastSelected)
			return;

		m_LastSelected = current;
		int kit = KitOfSource(current);
		if (kit >= 0)
			SwitchKit(kit);
	}

	//================================================================================================
	// Events
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	protected override void OnActivate()
	{
		// nothing that needs the world here: after a script reload the tool is activated before its world exists
		m_bActive = true;
		m_bStarted = false;
		m_LastSelected = null;
	}

	//------------------------------------------------------------------------------------------------
	//! Activates the kit on the first event, not in OnActivate: the editor activates the tool while the world is loading
	protected void Start()
	{
		Prepare();
		if (m_bStarted)
			return;

		m_bStarted = true;
		Print("GZ tool: started, kit " + KitName(m_iKit));
		Kit(m_iKit).OnActivate();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnDeActivate()
	{
		m_bActive = false;
		Print("GZ tool: deactivated (kit started: " + m_bStarted.ToString() + ")");
		if (!m_bStarted)
			return;

		m_bStarted = false;
		Prepare();
		Kit(m_iKit).OnDeActivate();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnBeforeUnloadWorld()
	{
		Print("GZ tool: world unloading (kit started: " + m_bStarted.ToString() + ")");
		if (!m_bStarted)
			return;

		Prepare();
		Kit(m_iKit).OnBeforeUnloadWorld();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnLeaveEvent()
	{
		if (!m_bStarted)
			return;

		Prepare();
		Kit(m_iKit).OnLeaveEvent();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnMouseMoveEvent(float x, float y)
	{
		Start();
		GZ_CanalNet.RunAsked(m_API);		// a canal piece's re-seat box
		m_Canal.LayWaiting(false);			// water of pieces placed just before
		WatchSelection();
		Kit(m_iKit).OnMouseMoveEvent(x, y);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		Start();
		m_Canal.LayWaiting(true);
		WatchSelection();
		int flags = buttons;
		if ((flags & 1) != 0 && PickOtherKit(x, y))
			return;

		Kit(m_iKit).OnMousePressEvent(x, y, buttons);
	}

	//------------------------------------------------------------------------------------------------
	//! A click on a piece of another kit selects it and hands over to that kit
	protected bool PickOtherKit(float x, float y)
	{
		vector traceStart, traceEnd, traceDir;
		IEntity entity;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.ENTS, traceStart, traceEnd, traceDir, entity) || !entity)
			return false;

		IEntitySource src = m_API.EntityToSource(entity);
		while (src && src.GetParent())
			src = src.GetParent();

		int kit = KitOfSource(src);
		if (kit < 0 || kit == m_iKit)
			return false;

		m_API.ClearEntitySelection();
		m_API.SetEntitySelection(src);
		m_LastSelected = src;
		SwitchKit(kit);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnMouseReleaseEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		Start();
		Kit(m_iKit).OnMouseReleaseEvent(x, y, buttons);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		Start();
		GZ_CanalNet.RunAsked(m_API);
		if (key == KeyCode.KC_HOME)
		{
			if (!isAutoRepeat)
				SwitchKit((m_iKit + 1) % KIT_COUNT);

			return;
		}

		Kit(m_iKit).OnKeyPressEvent(key, isAutoRepeat);
	}
}
#endif
