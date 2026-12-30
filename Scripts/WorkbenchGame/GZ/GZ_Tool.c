#ifdef WORKBENCH
//! The one tool for everything we build in the world editor: canal pieces, tunnel and cave pieces, dirt walls.
//!
//! Which kit answers follows the asset: select a piece (or click one) and the kit of that piece takes over, with its
//! own keys, ghost and strip. End goes to the next kit by hand. Each kit is the former tool of its own, unchanged:
//! Canal (hover), Entrance Snap (hover), Dirt wall (place). Their settings are listed below by kit.
[WorkbenchToolAttribute(name: "GZ", description: "Canal, tunnel, dirt wall, cave pieces and cables in one tool: the kit follows the selected or clicked piece, End switches the kit by hand. Keys are shown on each kit's strip.", awesomeFontCode: 0xF0AD)]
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

	[Attribute("1", UIWidgets.CheckBox, "A karez joins only karez: on a karez end only karez pieces are offered, and after a karez piece the tool (also N / B) stays on karez ends. The pieces that link a karez to the crouch tunnels (Trans_K_C, K_Side_C_*) are hidden. Off: they are offered again", category: "Tunnel")]
	bool m_bTunnelKarezOnly;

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

	[Attribute("3", UIWidgets.EditBox, "How close, in metres, the cursor ray has to pass to a node (outlet or free link end) to pick it", category: "Cave")]
	float m_fCavePickRadius;

	[Attribute("0.6", UIWidgets.EditBox, "Radius of the node balls, metres", category: "Cave")]
	float m_fCaveMarkerRadius;

	[Attribute("1", UIWidgets.CheckBox, "Show the choice as a see-through ghost in place, and its footprint outline (red when it overlaps a placed piece)", category: "Cave")]
	bool m_bCaveGhost;

	[Attribute("1", UIWidgets.CheckBox, "After placing a link, go on to its far end straight away (the room menu)", category: "Cave")]
	bool m_bCaveChain;

	[Attribute("0", UIWidgets.CheckBox, "Hide the placements that overlap a placed piece. Off (default): they stay selectable with a warning; key O switches this. The overlap is a sampled estimate of the footprints in plan", category: "Cave")]
	bool m_bCaveHideOverlaps;

	[Attribute("25", UIWidgets.EditBox, "Rooms only turn in quarter turns: the most the room's outlet may be off the link's end, degrees (the 25 degree rule)", category: "Cave")]
	float m_fCaveMaxResidual;

	[Attribute("0", UIWidgets.CheckBox, "Turn the new room by exactly the angle that makes its outlet meet the link (no quarter-turn rule, no residual)", category: "Cave")]
	bool m_bCaveFreeYaw;

	[Attribute("1", UIWidgets.EditBox, "Start value of the rotation sign: angleY = yaw x this (1 or -1). The kit reads the first placed piece back and flips it by itself if the editor turns the other way; this only changes where it starts", category: "Cave")]
	int m_iCaveYawSign;

	[Attribute("1", UIWidgets.CheckBox, "Call the piece-built hook (GZ_CaveHook.s_OnPieceBuilt) after every piece: the point where the wire generator will attach. Without a subscriber it only logs", category: "Cave")]
	bool m_bCaveHook;

	[Attribute("1", UIWidgets.CheckBox, "Mark every free node in the world with a ball (red free outlet, blue-grey plugged outlet, orange free link end)", category: "Cave")]
	bool m_bCaveFrontier;

	[Attribute("0.09", UIWidgets.EditBox, "Sag at mid-span as a share of the span length (0.09 = 18 cm on a 2 m span), less where rock or the head clearance is in the way. 0 = straight", category: "Cable")]
	float m_fCableSag;

	[Attribute("2.0", UIWidgets.EditBox, "Head clearance, m over the floor: a span that dips lower is drawn red (a warning, it can still be strung)", category: "Cable")]
	float m_fCableHeadClear;

	[Attribute("0.12", UIWidgets.EditBox, "How far the ring sits off the clicked rock, m", category: "Cable")]
	float m_fCableRingOffset;

	[Attribute("0.04", UIWidgets.EditBox, "How far the ring's pin reaches into the rock, m", category: "Cable")]
	float m_fCablePinEmbed;

	protected static const int KIT_CANAL = 0;
	protected static const int KIT_TUNNEL = 1;
	protected static const int KIT_WALL = 2;
	protected static const int KIT_CAVE = 3;
	protected static const int KIT_CABLE = 4;
	protected static const int KIT_COUNT = 5;

	protected ref GZ_CanalTool m_Canal = new GZ_CanalTool();
	protected ref GZ_TunnelSnapTool m_Tunnel = new GZ_TunnelSnapTool();
	protected ref GZ_DirtWallTool m_Wall = new GZ_DirtWallTool();
	protected ref GZ_CaveBuildTool m_Cave = new GZ_CaveBuildTool();
	protected ref GZ_CableKit m_Cable = new GZ_CableKit();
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
	[ButtonAttribute("Reload cave catalog")]
	protected void ButtonReloadCave()
	{
		Start();
		m_Cave.ReloadCatalog();
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_KitBase Kit(int kit)
	{
		if (kit == KIT_TUNNEL)
			return m_Tunnel;

		if (kit == KIT_WALL)
			return m_Wall;

		if (kit == KIT_CAVE)
			return m_Cave;

		if (kit == KIT_CABLE)
			return m_Cable;

		return m_Canal;
	}

	//------------------------------------------------------------------------------------------------
	protected static string KitName(int kit)
	{
		if (kit == KIT_TUNNEL)
			return "Tunnel";

		if (kit == KIT_WALL)
			return "Dirt wall";

		if (kit == KIT_CAVE)
			return "Cave";

		if (kit == KIT_CABLE)
			return "Cable";

		return "Canal";
	}

	//------------------------------------------------------------------------------------------------
	//! Hands the editor API and the settings to the kits (the settings are this tool's; the kits only read them)
	protected void Prepare()
	{
		m_Canal.m_API = m_API;
		m_Tunnel.m_API = m_API;
		m_Wall.m_API = m_API;
		m_Cave.m_API = m_API;
		m_Cable.m_API = m_API;
		m_Canal.Take(this);
		m_Tunnel.Take(this);
		m_Wall.Take(this);
		m_Cave.Take(this);
		m_Cable.Take(this);
	}

	//------------------------------------------------------------------------------------------------
	//! The kit a placed entity belongs to by the prefab it was made from, -1 for anything else. `piece` is the entity it was
	//! told by: the topmost one that is made from one of our pieces (the gate, not its door leaf; the wall, not the generator
	//! or the compound it stands under). A wall generator without a piece counts as wall as well
	protected int KitOfSource(IEntitySource src, out IEntitySource piece)
	{
		int kit = -1;
		IEntitySource generator;
		piece = src;
		for (IEntitySource at = src; at; at = at.GetParent())
		{
			int found = KitOfPrefab(at);
			if (found >= 0)
			{
				kit = found;
				piece = at;
			}

			BaseContainer prefab = at.GetAncestor();
			if (!generator && prefab)
			{
				string path = prefab.GetResourceName();
				path.ToLower();
				if (path.Contains("/gz_wg_dirtwall"))
					generator = at;
			}
		}

		if (kit < 0 && generator)
		{
			kit = KIT_WALL;
			piece = generator;
		}

		return kit;
	}

	//------------------------------------------------------------------------------------------------
	protected int KitOfPrefab(IEntitySource src)
	{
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

			// rings and pins of a cable
			if (path.Contains("cave_wire_"))
				return KIT_CABLE;

			if (path.Contains("prefabs/tunnels/caves/") || path.Contains("/adapter_mouth_"))
				return KIT_CAVE;

			// the modular cave pieces share the tunnel folder: told apart by name, before the tunnel kit claims them
			if (path.Contains("prefabs/tunnels/tt/tt_cave_shell_") || path.Contains("prefabs/tunnels/tt/tt_cave_link_") || path.Contains("prefabs/tunnels/tt/tt_cave_plug_"))
				return KIT_CAVE;

			if (path.Contains("prefabs/tunnels/"))
				return KIT_TUNNEL;

			// the coal mine's junction: its side branch is an opening of the tunnel kit
			if (path.Contains("/coalmineshaft_ussr_01_junction"))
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
	//! A new selection of a piece of another kit switches to that kit (not on every event: End may have chosen another)
	protected void WatchSelection()
	{
		IEntitySource current;
		if (m_API.GetSelectedEntitiesCount() > 0)
			current = m_API.GetSelectedEntity(0);

		if (current == m_LastSelected)
			return;

		m_LastSelected = current;
		IEntitySource piece;
		int kit = KitOfSource(current, piece);
		Print("GZ tool: selection changed, kit of it " + kit.ToString() + ", kit now " + KitName(m_iKit));
		if (kit >= 0 && m_iKit != KIT_CABLE)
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
		if ((flags & 1) != 0 && m_iKit != KIT_CABLE && PickOtherKit(x, y))
			return;

		Kit(m_iKit).OnMousePressEvent(x, y, buttons);
	}

	//------------------------------------------------------------------------------------------------
	//! The cave kit has just placed a mouthpiece: its far end is a tunnel opening, so the tunnel kit goes on from there
	protected void HandOver()
	{
		if (m_iKit != KIT_CAVE)
			return;

		IEntitySource mouth = m_Cave.TakeMouth();
		if (!mouth)
			return;

		m_LastSelected = mouth;
		SwitchKit(KIT_TUNNEL);
		m_Tunnel.OpenAt(mouth);
	}

	//------------------------------------------------------------------------------------------------
	//! A click on a piece of another kit selects it and hands over to that kit
	protected bool PickOtherKit(float x, float y)
	{
		vector traceStart, traceEnd, traceDir;
		IEntity entity;
		if (!m_API.TraceWorldPos(x, y, TraceFlags.ENTS, traceStart, traceEnd, traceDir, entity) || !entity)
			return false;

		IEntitySource src;
		int kit = KitOfSource(m_API.EntityToSource(entity), src);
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
		if (key == KeyCode.KC_END)
		{
			if (!isAutoRepeat)
				SwitchKit((m_iKit + 1) % KIT_COUNT);

			return;
		}

		Kit(m_iKit).OnKeyPressEvent(key, isAutoRepeat);
		HandOver();
	}
}
#endif
