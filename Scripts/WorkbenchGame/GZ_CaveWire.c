#ifdef WORKBENCH
//! GZ cave wire generator (2026-12-20): hangs vanilla powerline wires from the ceiling along the route centreline of every cave piece.
//!
//! WHAT IT DOES
//!   Link piece: one wire along its walkable route (standing route if it has one, else crouch, else prone), from the bulge at end A to the bulge at end B.
//!   Room: all its outlets are wired to each other along the room's own routes, also without a link (rooms are often snapped straight onto rooms). With 'Rooms: wire every outlet'
//!         off: only the outlets that a link is joined to (a link socket within 3.5 m of the outlet) are wired to each other (outlet to outlet; with only one
//!         joined outlet: to the room centre). The start of that room route that runs beside the link's own wire is cut off and the room wire is joined to the link wire's end.
//!   Plugs get nothing. Skylight pieces are wired like every other link (wire only, there are no lamps in this tool).
//!   Hooks sit every ~1.75 m on the ceiling (a ray up from the floor above the route, 0.12 m off the surface along its normal); where the ceiling refuses (steep wall, overhang) the cable hangs
//!   from the WALL instead (Wall hooks). A span is checked SAG-AWARE (the sagged curve sampled every 0.15 m, 6 cm of free space to the rock at every sample, the engine has no find_nearest so the
//!   free-space test is a fan of six short rays); a blocked span gets extra hooks by halving (up to 'Subdivision passes', 6); a hook that cannot be found at all splits the wire, short gaps
//!   (<= Max gap) are bridged when the sagged line is free; spans that stay blocked are listed in the log.
//!   Wires are vanilla PowerlineEntity (default wire material), named GZW_<piece entity id>_<n>, so they can be found again after a save / reload and deleted with their piece.
//!
//! HOW IT RUNS
//!   a) By itself: the plugin subscribes to GZ_CaveHook.s_OnPieceBuilt (invoked by the cave kit of the GZ tool after every piece it places) when "Build wires when a piece is placed" is on.
//!      The hook is the one line   GZ_CaveHook.s_OnPieceBuilt.Insert(OnPieceBuilt);   in GZ_CaveWirePlugin.Attach (this file); nothing in GZ_CaveBuildTool.c had to change.
//!   b) By hand: select cave pieces (or a prefab that contains them, e.g. TT_CaveTest1) and press the plugin's "Rebuild wires for selection" button / Plugins > GZ Cave Wire.
//!   Piece data: $profile:GZ_CaveRoutes.txt (Docs/blender/caves/cave_wire_routes.py). Log: Print lines starting "GZ_CaveWire" and $profile:GZ_CaveWire.txt.
//!   API for other scripts: GZ_CaveWire.BuildForPiece(IEntity piece, WorldEditorAPI api), DeleteForPiece, DeleteAll, SetVisibleAll.
//! NOT VERIFIED (never compiled or run when written): see Docs/CaveModular_Handoff.md, section 13.
//!
//! TUNNEL PIECES AND TUNNEL ROOMS (2026-12-21, handoff Docs/Handoff_Mistral_2026-12-21_wires.md): no route file. The routes are traced at runtime:
//!   Corridor piece (<piece>_Sup / _SupL / _SupLamp / _SupLampL): its two PATH sockets (from the tunnel catalog, $profile:GZ_TunnelCatalog_TT.txt) are the
//!   joint spots; a corridor follower walks the piece from one to the other (walls found with rays, floor with a ray down at every step) and the cable
//!   runs along one wall: side 0 (_Sup, _SupLamp) = the RIGHT wall seen from the piece's origin, side 1 (_SupL, _SupLampL) = the left. At every joint the
//!   line is pinned exactly where the built-in cable model used to end: 1.68 m up, 0.725 m off the middle (ts_rollout.py lib.CABLE_X / CABLE_Z), so
//!   pieces, rooms and the old junction boxes meet. A lamp piece (_SupLamp) gets a hook at the lamp's station so the lamp's own feed wire (TT_Sup_Lamp,
//!   which stays) meets the line.
//!   Tunnel room (Room_*, 15 prefabs in Prefabs/Tunnels/Rooms/): every outlet gets BOTH cable spots (one per wall, same 1.68 / 0.725 convention) joined by
//!   a short hop over the doorframe arch, and the line is chained through the room's Pow_Lamp children (they lose their feed with the TT_Pow_<room> cable
//!   model, so the line has to reach them). Anchors are visited in outlet order; spans are sag-checked, head-checked and never cross an opening.
//!   The snap tool and the tunnel generator call the same GZ_CaveHook.s_OnPieceBuilt as the cave kit.
//! ROUTING RULES (all pieces, the thresholds are plugin settings): a span never crosses an opening (room outlet, piece end, doorway, junction branch);
//!   the lowest point of a span, sag included, stays above the head clearance of its passage; where the line climbs from wall to ceiling the hooks sit
//!   closely (Climb spacing); slack is welcome where the line stays above the Slack clearance. The log counts, per piece, the spans that cross an
//!   opening and the spans that dip below the clearance (both should be 0).

//------------------------------------------------------------------------------------------------
class GZ_CaveRouteSock
{
	string m_sId;
	vector m_vPos;		// Enfusion piece-local (x, z, y of the Blender frame)
	vector m_vInto;		// horizontal, piece-local
}

//------------------------------------------------------------------------------------------------
class GZ_CaveRoutePt
{
	vector m_vPos;		// floor point, piece-local
	vector m_vNormal;	// ceiling normal, piece-local
	float m_fCeil;		// ceiling height straight above (absolute, piece-local y); only valid when m_bCeil
	bool m_bCeil;
}

//------------------------------------------------------------------------------------------------
class GZ_CaveRoute
{
	string m_sFrom;
	string m_sTo;
	string m_sStance;
	float m_fLength;
	ref array<ref GZ_CaveRoutePt> m_aPts = {};
}

//------------------------------------------------------------------------------------------------
class GZ_CaveRoutePiece
{
	string m_sName;
	bool m_bRoom;
	ref array<ref GZ_CaveRouteSock> m_aSocks = {};
	ref array<ref GZ_CaveRoute> m_aRoutes = {};

	//! The route between two socket ids, either order (a link: A and B; a room: outlets "1", "2", ...; to == "C": outlet to the room centre)
	GZ_CaveRoute FindRoute(string a, string b)
	{
		foreach (GZ_CaveRoute route : m_aRoutes)
		{
			if (route.m_sFrom == a && route.m_sTo == b)
				return route;

			if (route.m_sFrom == b && route.m_sTo == a)
				return route;
		}

		return null;
	}
}

//------------------------------------------------------------------------------------------------
class GZ_CaveRouteDb
{
	static const string FILE = "$profile:GZ_CaveRoutes.txt";

	ref array<ref GZ_CaveRoutePiece> m_aPieces = {};

	//------------------------------------------------------------------------------------------------
	GZ_CaveRoutePiece Find(string name)
	{
		foreach (GZ_CaveRoutePiece piece : m_aPieces)
		{
			if (piece.m_sName == name)
				return piece;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	//! Blender frame (x right, y forward, z up) to Enfusion piece-local (x, z, y)
	static vector FromBlender(float x, float y, float z)
	{
		return Vector(x, z, y);
	}

	//------------------------------------------------------------------------------------------------
	bool Load()
	{
		m_aPieces.Clear();
		if (!FileIO.FileExists(FILE))
			return false;

		FileHandle file = FileIO.OpenFile(FILE, FileMode.READ);
		if (!file)
			return false;

		string line;
		GZ_CaveRoutePiece piece;
		GZ_CaveRoute route;
		while (file.ReadLine(line) >= 0)
		{
			line.Trim();
			if (line.IsEmpty() || line.IndexOf("#") == 0)
				continue;

			array<string> f = {};
			line.Split(";", f, false);
			string tag = f[0];
			if (tag == "PIECE" && f.Count() >= 3)
			{
				piece = new GZ_CaveRoutePiece();
				piece.m_sName = f[1];
				piece.m_bRoom = (f[2] == "room");
				m_aPieces.Insert(piece);
				route = null;
			}
			else if (tag == "SOCK" && piece && f.Count() >= 7)
			{
				GZ_CaveRouteSock sock = new GZ_CaveRouteSock();
				sock.m_sId = f[1];
				sock.m_vPos = FromBlender(f[2].ToFloat(), f[3].ToFloat(), f[4].ToFloat());
				sock.m_vInto = FromBlender(f[5].ToFloat(), f[6].ToFloat(), 0);
				piece.m_aSocks.Insert(sock);
			}
			else if (tag == "ROUTE" && piece && f.Count() >= 5)
			{
				route = new GZ_CaveRoute();
				route.m_sFrom = f[1];
				route.m_sTo = f[2];
				route.m_sStance = f[3];
				route.m_fLength = f[4].ToFloat();
				piece.m_aRoutes.Insert(route);
			}
			else if (tag == "P" && route && f.Count() >= 8)
			{
				GZ_CaveRoutePt pt = new GZ_CaveRoutePt();
				pt.m_vPos = FromBlender(f[1].ToFloat(), f[2].ToFloat(), f[3].ToFloat());
				if (f[4] != "-")
				{
					pt.m_bCeil = true;
					pt.m_fCeil = f[4].ToFloat();
				}

				pt.m_vNormal = FromBlender(f[5].ToFloat(), f[6].ToFloat(), f[7].ToFloat());
				route.m_aPts.Insert(pt);
			}
		}

		file.Close();
		return m_aPieces.Count() > 0;
	}
}

//------------------------------------------------------------------------------------------------
//! Settings of one run (the plugin fills them from its attributes)
class GZ_CaveWireCfg
{
	float m_fSpacing = 1.75;		// m between hooks along the route
	float m_fMaxGap = 5.0;			// m: widest span across a place without a hook (no ceiling found there)
	float m_fHookOffset = 0.12;		// m off the ceiling surface along its normal
	bool m_bTraceAll = true;		// retry a missed ray without the include list of the pieces (pieces inside a parent prefab)
	float m_fReach = 10.0;			// m: the ray up starts 0.3 m above the floor and goes this far
	float m_fMaxHead = 7.0;			// m: ceiling more than this above the floor is not a ceiling for a hook (open shaft, skylight)
	float m_fJoinRadius = 3.5;		// m: a link socket this close to a room outlet is joined to it
	bool m_bAllOutlets = true;	// rooms: wire every outlet, not only those with a link joined
	bool m_bOneEntity = true;		// one PowerlineEntity with many cables per wire run; false (or when the cable count read back is wrong): one entity per span
	bool m_bVisible = true;			// editor visibility of the wires made (the eye icon of the entity)
	bool m_bClearCheck = true;		// sag-aware span clearance (port of cave_wire_port.py seg_clear, 2026-12-20): the span is sampled on the sagged curve and every sample must keep m_fClearMargin free; false = the old straight centre ray
	float m_fSagDip = 0.12;			// m of cable sag at mid-span the clearance test assumes (same value as the offline report)
	float m_fClearMargin = 0.06;		// m of free space to the rock every sample of the sagged curve must keep (cable radius + skin)
	bool m_bWallHooks = true;		// where the ceiling refuses a hook (steep wall, overhang), hang the cable from the WALL (horizontal rays, the face must look back at the route)
	int m_iSubPasses = 6;			// subdivision passes on blocked spans (the sag-aware test catches more, so 6 instead of 4)
	bool m_bHookMeshes = true;	// rusty anchor meshes (TT_Cave_Wire_Hook) at the hook points so the cables visibly hang from something; ceiling hooks only (rotationally symmetric mesh growing towards the ceiling, wall hooks would need a pitch angle)

	// ---- tunnel pieces and tunnel rooms (2026-12-21) ----
	bool m_bTunnels = true;			// hang wires on timbered tunnel pieces (<piece>_Sup*) and tunnel rooms (Room_*), traced at runtime, no route file
	bool m_bTunnelsFlipSide = false;	// swap the cable wall of tunnel pieces (right <-> left), a one-click check of the side convention
	float m_fJointZ = 1.68;			// m above the floor where the line is pinned at a tunnel joint (the built-in cable's height, ts_lib CABLE_Z)
	float m_fJointX = 0.725;		// m either side of the joint's middle where the line is pinned (ts_lib CABLE_X)

	// ---- routing rules (2026-12-21, Job C) ----
	float m_fHeadClearS = 2.0;		// m over the floor the lowest point of a span (sag included) must keep in a standing passage
	float m_fHeadClearC = 0.9;		// the same in a crouch passage (a low ceiling is not a violation: the line keeps tight in the corner)
	float m_fHeadClearP = 0.5;		// the same in a prone passage
	float m_fHeadClearTunnel = 1.5;	// corridor pieces and tunnel rooms: the joint pins sit at m_fJointZ, so their clearance is lower than a cave's
	float m_fSlackClear = 2.5;		// m over the floor: above this a span may sag and stay long (slack is welcome where there is room)
	float m_fOpeningRadius = 0.75;	// m: a sagged span that comes this close to the middle of an opening it does not end in, below the head clearance, crosses it
	float m_fClimbSpacing = 0.5;	// m between hooks where the line climbs from wall to ceiling (well supported, no sag on the climb)

	// ---- sag, merging, pins (2026-12-21) ----
	float m_fSagRatio = 0.09;		// mid-span dip as a share of the span's length, built into the cable points (0 = straight spans)
	float m_fMaxSpan = 4.5;			// m: hooks are left out up to this span where the line is high above the floor (m_fSlackClear)
	float m_fMergeRadius = 1.0;		// m: parts of a run this close to another run are dropped and the rest branches off it (0 = off)
	float m_fPinEmbed = 0.04;		// m the pin reaches into the rock (the collider it is aimed at is coarser than the mesh you see)
}

//------------------------------------------------------------------------------------------------
//! A cave piece found in the world, with its sockets in world space
class GZ_CaveWirePiece
{
	IEntity m_Entity;
	string m_sName;
	string m_sOwner;
	GZ_CaveRoutePiece m_Def;
	ref array<vector> m_aSockWorld = {};
	ref array<vector> m_aSockIntoWorld = {};		// horizontal, INTO the piece (tunnel pieces: -socket dir; used by the opening tests)
	int m_iKind;			// 0 cave room, 1 cave link / mouthpiece, 2 timbered tunnel corridor, 3 tunnel room
	GZ_TunnelPieceDef m_TDef;	// the tunnel catalog def (kinds 2 and 3)
}

//------------------------------------------------------------------------------------------------
class GZ_CaveHookNode
{
	float m_fS;			// arc length along the route
	vector m_vFloor;
	vector m_vLat;		// horizontal unit vector across the route
	bool m_bOk;
	vector m_vHook;

	// cave routes: every place the cable could hang from here, and the line picked through them
	ref array<vector> m_aCand = {};
	ref array<bool> m_aCandWall = {};
	ref array<float> m_aCost = {};
	ref array<int> m_aBack = {};
	ref array<int> m_aBan = {};		// steps from m_BanPrev that turned out blocked or low (previous pick * 100 + own pick)
	GZ_CaveHookNode m_BanPrev;
	int m_iPick = -1;
}

//------------------------------------------------------------------------------------------------
class GZ_CaveWire
{
	static const ResourceName WIRE = "{613763D114E7CD1C}Prefabs/WEGenerators/Powerline/Powerline.et";
	static const ResourceName WIRE_MATERIAL = "{25E7B231D61CBC4F}Assets/Tunnels/Cave/Modular/TT_Cave_Wire.emat";	// the base game wire with the wind off: that one swings sideways underground too
	// the hook is two entities since 2026-12-21: an upright ring the cable runs through, and a pin from the ring into the nearest rock
	static const ResourceName RING = "{7D6D6615424F5208}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Ring.et";
	static const ResourceName PIN_10 = "{65AAC0FCBB5DD4AF}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Pin_10.et";
	static const ResourceName PIN_18 = "{B00BF973A677BBDB}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Pin_18.et";
	static const ResourceName PIN_30 = "{00B6F8EBCF9C1903}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Pin_30.et";
	static const ResourceName PIN_45 = "{480556D824E160C9}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Pin_45.et";
	static const ResourceName PIN_65 = "{2B257DE01D3F7EDC}Prefabs/Tunnels/Caves/Parts/Cave_Wire_Pin_65.et";
	static const string NAME_PREFIX = "GZW_";
	static const string LOG_FILE = "$profile:GZ_CaveWire.txt";

	static ref GZ_CaveRouteDb s_Db;
	static ref GZ_CaveWireCfg s_Cfg = new GZ_CaveWireCfg();
	static ref GZ_TunnelCatalog s_TunDb;		// the tunnel catalog ($profile:GZ_TunnelCatalog_TT.txt): sockets of tunnel pieces and rooms, no route file needed

	// the tunnel cable convention (ts_lib CABLE_X / CABLE_Z, see the header)
	static const float TUNNEL_CABLE_X = 0.725;
	static const float TUNNEL_CABLE_Z = 1.68;

	//------------------------------------------------------------------------------------------------
	// tunnel piece names
	//------------------------------------------------------------------------------------------------
	//! A timbered corridor piece: <piece>_Sup / _SupL / _SupLamp / _SupLampL (GZ_TunnelTimber.Stem, written out to keep this file standing alone)
	static bool IsTunnelSup(string name)
	{
		return name.EndsWith("_Sup") || name.EndsWith("_SupL") || name.EndsWith("_SupLamp") || name.EndsWith("_SupLampL");
	}

	//------------------------------------------------------------------------------------------------
	//! A tunnel room prefab: Room (the plain room) and Room_Aid .. Room_Sleeping (Prefabs/Tunnels/Rooms/)
	static bool IsTunnelRoom(string name)
	{
		return name == "Room" || name.StartsWith("Room_");
	}

	//------------------------------------------------------------------------------------------------
	static bool IsTunnelPiece(string name)
	{
		return IsTunnelSup(name) || IsTunnelRoom(name);
	}

	//------------------------------------------------------------------------------------------------
	//! The cable wall of a timbered piece: 0 right (_Sup, _SupLamp), 1 left (_SupL, _SupLampL), seen from the piece's origin
	static int TunnelSide(string name)
	{
		int side = 0;
		if (name.EndsWith("L"))
			side = 1;

		return side;
	}

	//------------------------------------------------------------------------------------------------
	//! The horizontal direction to the RIGHT of a forward direction (Blender x -> Enfusion x, forward y -> z: seen from the origin
	//! looking along +Z the right wall is +X, which is where ts_rollout puts the side-0 cable)
	static vector RightOf(vector dir)
	{
		return Vector(dir[2], 0, -dir[0]);
	}

	//------------------------------------------------------------------------------------------------
	//! Loads the tunnel catalog (its own profile file; never rebuilt here). Null: no catalog yet (the tunnel tools build it).
	static GZ_TunnelCatalog TunDb(bool reload)
	{
		if (!s_TunDb || reload)
		{
			s_TunDb = new GZ_TunnelCatalog(GZ_TunnelCatalog.KIT_TT);
			bool ok = s_TunDb.Load();
			Log(string.Format("tunnel catalog %1: loaded %2, %3 pieces", s_TunDb.m_sFile, ok, s_TunDb.m_aPieces.Count()));
			if (!ok)
			{
				s_TunDb = null;
				return null;
			}
		}

		return s_TunDb;
	}

	protected WorldEditorAPI m_API;
	protected BaseWorld m_World;
	protected ref GZ_CaveWireCfg m_Cfg;
	protected ref array<IEntity> m_aParts = {};
	protected int m_iProbeLog;
	protected ref array<ref GZ_CaveWirePiece> m_aPieces = {};
	protected int m_iWiresMade;
	protected int m_iSpansMade;
	protected int m_iHooksMissed;
	protected int m_iExtraHooks;
	protected int m_iWallHooks;
	protected int m_iHooksMade;
	protected int m_iBlockedSpans;
	protected ref array<string> m_aBlocked = {};
	protected ref array<vector> m_aHooked = {};	// hook points of this build that already have a ring and pin (branches share points)
	protected int m_iMerged;			// hook points dropped because another run already goes there
	protected int m_iThinned;			// hook points left out for a longer hanging span
	protected int m_iPins;
	protected int m_iPinsShort;			// hook points with no rock within the longest pin
	protected int m_iPinsTurned;		// pins whose axis read back wrong after creation
	protected int m_iCrossOpen;			// spans (of this build) that cross an opening they do not end in
	protected int m_iBelowClear;			// spans whose lowest sagged point dips below the head clearance of their passage
	protected int m_iFixedCross;			// spans that crossed an opening and were rerouted over the arch

	//------------------------------------------------------------------------------------------------
	void GZ_CaveWire(WorldEditorAPI api, GZ_CaveWireCfg cfg)
	{
		m_API = api;
		m_World = api.GetWorld();
		m_Cfg = cfg;
	}

	//------------------------------------------------------------------------------------------------
	static void Log(string text)
	{
		string full = "GZ_CaveWire " + text;
		Print(full);
		FileHandle file = FileIO.OpenFile(LOG_FILE, FileMode.APPEND);
		if (file)
		{
			file.WriteLine(full);
			file.Close();
		}
	}

	//------------------------------------------------------------------------------------------------
	static string V(vector v)
	{
		return string.Format("%1 %2 %3", v[0].ToString(6, 2), v[1].ToString(6, 2), v[2].ToString(6, 2));
	}

	//------------------------------------------------------------------------------------------------
	static GZ_CaveRouteDb Db(bool reload)
	{
		if (!s_Db || reload)
		{
			s_Db = new GZ_CaveRouteDb();
			bool ok = s_Db.Load();
			Log(string.Format("route file %1: loaded %2, %3 pieces", GZ_CaveRouteDb.FILE, ok, s_Db.m_aPieces.Count()));
		}

		return s_Db;
	}

	//------------------------------------------------------------------------------------------------
	//! Public API: builds (or rebuilds) the wires of one cave piece and of the rooms joined to it. False: nothing built (unknown piece, no route data).
	static bool BuildForPiece(IEntity piece, WorldEditorAPI api)
	{
		if (!piece || !api)
			return false;

		GZ_CaveWire wire = new GZ_CaveWire(api, s_Cfg);
		return wire.BuildPiece(piece, true);
	}

	//------------------------------------------------------------------------------------------------
	//! Public API: deletes the wires that belong to this piece
	static int DeleteForPiece(IEntity piece, WorldEditorAPI api)
	{
		if (!piece || !api)
			return 0;

		GZ_CaveWire wire = new GZ_CaveWire(api, s_Cfg);
		return wire.DeleteOwned(wire.OwnerId(piece));
	}

	//------------------------------------------------------------------------------------------------
	//! Public API: deletes every wire this tool made (by name), in the whole world
	static int DeleteAll(WorldEditorAPI api)
	{
		if (!api)
			return 0;

		GZ_CaveWire wire = new GZ_CaveWire(api, s_Cfg);
		return wire.DeleteWhere("", false);
	}

	//------------------------------------------------------------------------------------------------
	//! Public API: shows / hides (editor visibility) every wire this tool made
	static int SetVisibleAll(WorldEditorAPI api, bool visible)
	{
		if (!api)
			return 0;

		array<IEntitySource> all = {};
		GZ_CaveWire wire = new GZ_CaveWire(api, s_Cfg);
		wire.ScanWires(all);
		foreach (IEntitySource src : all)
			api.SetEntityVisible(src, visible, false);

		return all.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! Public API: orphan clean-up (wires whose piece is gone) + rebuild of the pieces near a point; used when a plug was placed
	static void RebuildAround(vector pos, WorldEditorAPI api)
	{
		GZ_CaveWire wire = new GZ_CaveWire(api, s_Cfg);
		wire.DeleteWhere("", true);
		wire.RebuildNear(pos, 14.0, null);
	}

	//------------------------------------------------------------------------------------------------
	// names and ids
	//------------------------------------------------------------------------------------------------
	//! The entity id as text (never a native call on it)
	string OwnerId(IEntity e)
	{
		return string.Format("%1", e.GetID());
	}

	//------------------------------------------------------------------------------------------------
	//! Cave_Link_07_Porch for a prefab {GUID}Prefabs/Tunnels/Caves/Links/Cave_Link_07_Porch.et
	static string ModelName(IEntity e)
	{
		string name = "";
		EntityPrefabData data = e.GetPrefabData();
		if (data)
		{
			name = FilePath.StripPath(data.GetPrefabName());
			int n = name.Length();
			if (n > 3 && name.Substring(n - 3, 3) == ".et")
				name = name.Substring(0, n - 3);
		}

		// children of a prefab such as TT_CaveTest1 / TT_CaveTest2 carry no prefab data of their own (the log said model ''): the model name is the same, Cave_Link_07_Porch.xob
		// mouthpieces (Adapter_Mouth_*, 2026-12-21) are links of the wire generator: their prefab name is the route piece name, so the mesh fallback must not override it
		if (!name.Contains("Cave_Shell_") && !name.Contains("Cave_Link_") && !name.Contains("Cave_Plug_") && !name.Contains("Adapter_Mouth_"))
		{
			VObject mesh = e.GetVObject();
			if (mesh)
			{
				string model = FilePath.StripPath(mesh.GetResourceName());
				int m = model.Length();
				if (m > 4 && model.Substring(m - 4, 4) == ".xob")
					model = model.Substring(0, m - 4);

				if (model.Contains("TT_Cave_"))
					name = model;
			}
		}

		return name;
	}

	//------------------------------------------------------------------------------------------------
	// geometry helpers
	//------------------------------------------------------------------------------------------------
	static vector ToWorld(IEntity e, vector local)
	{
		vector p = local;
		IEntity cur = e;
		while (cur)
		{
			p = cur.CoordToParent(p);
			cur = cur.GetParent();
		}

		return p;
	}

	//------------------------------------------------------------------------------------------------
	static vector DirToWorld(IEntity e, vector local)
	{
		vector d = local;
		IEntity cur = e;
		while (cur)
		{
			d = cur.VectorToParent(d);
			cur = cur.GetParent();
		}

		return d;
	}

	//------------------------------------------------------------------------------------------------
	//! Distance in the horizontal plane (x, z) from a point to the segment a-b
	static float SegDistXZ(vector p, vector a, vector b)
	{
		float abx = b[0] - a[0];
		float abz = b[2] - a[2];
		float len2 = abx * abx + abz * abz;
		float t = 0;
		if (len2 > 0.000001)
			t = Math.Clamp(((p[0] - a[0]) * abx + (p[2] - a[2]) * abz) / len2, 0, 1);

		float dx = p[0] - (a[0] + abx * t);
		float dz = p[2] - (a[2] + abz * t);
		return Math.Sqrt(dx * dx + dz * dz);
	}

	//------------------------------------------------------------------------------------------------
	static float DistXZToPoly(vector p, notnull array<vector> poly)
	{
		float best = 1000000;
		for (int i = 0; i < poly.Count() - 1; i++)
		{
			float d = SegDistXZ(p, poly[i], poly[i + 1]);
			if (d < best)
				best = d;
		}

		if (poly.Count() == 1)
		{
			vector only = poly[0];
			float ox = p[0] - only[0];
			float oz = p[2] - only[2];
			best = Math.Sqrt(ox * ox + oz * oz);
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! The lowest ceiling above the floor a hook may have (m): a wire may hang low where the rock of a neighbouring piece (the lobes of a link) reaches into the route
	static float HeadFor(string stance)
	{
		if (stance == "P")
			return 0.5;

		return 0.8;
	}

	//------------------------------------------------------------------------------------------------
	// scanning the world
	//------------------------------------------------------------------------------------------------
	protected bool IsCaveSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor; depth++)
		{
			string path = ancestor.GetResourceName();
			// Adapter_Mouth_* (mouthpieces, 2026-12-21): their prefabs sit in Prefabs/Tunnels/Pieces/Adapters/, not in Tunnels/Caves/
			// timbered tunnel pieces (2026-12-21): Prefabs/Tunnels/Support/Pieces/; tunnel rooms: Prefabs/Tunnels/Rooms/
			if (path.Contains("Tunnels/Caves/") || path.Contains("Tunnels/Pieces/Adapters/") || path.Contains("Tunnels/Support/Pieces/") || path.Contains("Tunnels/Rooms/") || path.Contains("CaveTest"))
				return true;

			ancestor = ancestor.GetAncestor();
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Every cave piece (also children of a prefab such as TT_CaveTest1) within `radius` of `centre` that has route data goes into m_aPieces. Plugs are not wired and not listed.
	//! Timbered tunnel pieces and tunnel rooms (2026-12-21) go in as well (kind 2 / 3, their sockets from the tunnel catalog).
	protected void GatherPieces(IEntity e, vector centre, float radius)
	{
		string name = ModelName(e);
		GZ_CaveRoutePiece def = null;
		GZ_TunnelPieceDef tdef = null;
		int kind = -1;
		if (name.Contains("Cave_Shell_") || name.Contains("Cave_Link_") || name.Contains("Adapter_Mouth_"))
		{
			def = Db(false).Find(name);
			if (def && def.m_bRoom)
				kind = 0;
			else if (def)
				kind = 1;
		}
		else if (IsTunnelPiece(name) && m_Cfg.m_bTunnels)
		{
			tdef = TunDb(false).Find(name);
			if (tdef)
			{
				kind = 2;
				if (IsTunnelRoom(name))
					kind = 3;
			}
		}

		if (kind >= 0 && (def || tdef))
		{
			vector origin = e.GetOrigin();
			if (vector.Distance(origin, centre) <= radius)
			{
				GZ_CaveWirePiece p = new GZ_CaveWirePiece();
				p.m_Entity = e;
				p.m_sName = name;
				p.m_sOwner = OwnerId(e);
				p.m_Def = def;
				p.m_TDef = tdef;
				p.m_iKind = kind;
				if (def)
				{
					foreach (GZ_CaveRouteSock sock : def.m_aSocks)
					{
						p.m_aSockWorld.Insert(ToWorld(e, sock.m_vPos));
						p.m_aSockIntoWorld.Insert(DirToWorld(e, sock.m_vInto));
					}
				}
				else
				{
					foreach (GZ_TunnelSocketDef sock : tdef.m_aSockets)
					{
						p.m_aSockWorld.Insert(ToWorld(e, sock.m_vPos));
						vector into = DirToWorld(e, sock.m_vDir * -1.0);
						into[1] = 0;
						if (into.Length() > 0.0001)
							into.Normalize();
						else
							into = Vector(0, 0, 1);

						p.m_aSockIntoWorld.Insert(into);
					}
				}

				m_aPieces.Insert(p);
			}
		}

		IEntity child = e.GetChildren();
		while (child)
		{
			GatherPieces(child, centre, radius);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void FindPieces(vector centre, float radius)
	{
		m_aPieces.Clear();
		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src)
				continue;

			if (!IsCaveSource(src))
				continue;

			IEntity e = m_API.SourceToEntity(src);
			if (e)
				GatherPieces(e, centre, radius);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CaveWirePiece PieceOf(IEntity e)
	{
		foreach (GZ_CaveWirePiece p : m_aPieces)
		{
			if (p.m_Entity == e)
				return p;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	protected void CollectParts(IEntity e)
	{
		m_aParts.Insert(e);
		IEntity child = e.GetChildren();
		while (child)
		{
			CollectParts(child);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! All wires this tool made (by name prefix GZW_)
	void ScanWires(notnull array<IEntitySource> wires)
	{
		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src)
				continue;

			string name = src.GetName();
			if (name.Length() > NAME_PREFIX.Length() && name.IndexOf(NAME_PREFIX) == 0)
				wires.Insert(src);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Deletes the wires of one owner. Returns how many.
	int DeleteOwned(string owner)
	{
		return DeleteWhere(owner, false);
	}

	//------------------------------------------------------------------------------------------------
	//! owner != "": wires of that owner. owner == "" and orphansOnly: wires whose piece no longer stands (the pieces of the whole world are looked up). owner == "" and !orphansOnly: all wires.
	int DeleteWhere(string owner, bool orphansOnly)
	{
		array<IEntitySource> wires = {};
		ScanWires(wires);
		array<string> live = {};
		if (orphansOnly)
		{
			FindPieces(vector.Zero, 1000000);
			foreach (GZ_CaveWirePiece p : m_aPieces)
				live.Insert(p.m_sOwner);
		}

		array<IEntitySource> kill = {};
		foreach (IEntitySource w : wires)
		{
			string name = w.GetName();
			if (owner != "")
			{
				if (name.Contains(NAME_PREFIX + owner + "_"))
					kill.Insert(w);

				continue;
			}

			if (!orphansOnly)
			{
				kill.Insert(w);
				continue;
			}

			// runs laid by hand (GZ cable kit) belong to no piece: never orphans
			if (name.IndexOf(NAME_PREFIX + "path") == 0)
				continue;

			bool found = false;
			foreach (string id : live)
			{
				if (name.Contains(NAME_PREFIX + id + "_"))
				{
					found = true;
					break;
				}
			}

			if (!found)
				kill.Insert(w);
		}

		if (kill.Count() == 0)
			return 0;

		m_API.BeginEntityAction("GZ cave wire: delete wires");
		foreach (IEntitySource k : kill)
			m_API.DeleteEntity(k);

		m_API.EndEntityAction();
		return kill.Count();
	}

	//------------------------------------------------------------------------------------------------
	// tracing
	//------------------------------------------------------------------------------------------------
	protected bool Trace(vector from, vector to, out vector hit, out vector normal)
	{
		TraceParam trace = new TraceParam();
		trace.Start = from;
		trace.End = to;
		trace.Flags = TraceFlags.ENTS;
		if (!m_aParts.IsEmpty())
			trace.IncludeArray = m_aParts;

		float f = m_World.TraceMove(trace, null);
		if (f >= 1 && m_aParts.IsEmpty())
			return false;

		if (f >= 1)
		{
			// pieces that are children of a prefab (TT_CaveTest1/2) were missed by the include list in the first test (hit 0 at every probe): a second trace over everything.
			// The ray starts inside the cave, so the first thing it meets going up is the piece's own ceiling.
			if (!m_Cfg.m_bTraceAll)
				return false;

			trace = new TraceParam();
			trace.Start = from;
			trace.End = to;
			trace.Flags = TraceFlags.ENTS;
			f = m_World.TraceMove(trace, null);
			if (f >= 1)
				return false;

			if (m_iProbeLog < 8)
			{
				string hitName = "?";
				if (trace.TraceEnt)
					hitName = trace.TraceEnt.ClassName();

				Log("probe: the include list missed, trace over everything hit " + hitName + " collider '" + trace.ColliderName + "'");
			}
		}

		hit = from + (to - from) * f;
		normal = trace.TraceNorm;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Height of a point over the floor straight below it; -1 = nothing below
	protected float OverFloor(vector p)
	{
		vector hit;
		vector normal;
		if (!Trace(p, p - Vector(0, 12, 0), hit, normal))
			return -1;

		return p[1] - hit[1];
	}

	//------------------------------------------------------------------------------------------------
	//! True when the sagged span a..b comes below the head clearance although the passage there is high enough for it
	protected bool SpanLow(vector a, vector b, float clearH)
	{
		float dip = m_Cfg.m_fSagDip * 4.0;
		for (int i = 0; i <= 4; i++)
		{
			float t = i * 0.25;
			vector p = a + (b - a) * t;
			p[1] = p[1] - dip * t * (1.0 - t);
			float over = OverFloor(p);
			if (over < 0 || over >= clearH - 0.05)
				continue;

			vector hit;
			vector normal;
			if (!Trace(p, p + Vector(0, 8, 0), hit, normal))
				return true;

			if (over + hit[1] - p[1] >= clearH + m_Cfg.m_fSagDip + 0.1)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Every place the cable could hang from at one route point: ceiling hits (middle and four offsets across) and both side walls at three heights.
	//! Nothing below the head clearance is offered, except where the ceiling itself is lower (then tight under it). Walls further than 4 m off the route do not count.
	protected void AddCandidates(notnull GZ_CaveHookNode node, float minHead, float clearH)
	{
		vector floorW = node.m_vFloor;
		vector lat = node.m_vLat;
		float low = clearH + m_Cfg.m_fSagDip + 0.05;
		vector from = floorW + Vector(0, 0.3, 0);
		vector hit;
		vector normal;
		bool hitOk = Trace(from, from + Vector(0, m_Cfg.m_fReach, 0), hit, normal);
		if (hitOk)
			low = Math.Min(low, Math.Max(0.4, hit[1] - floorW[1] - 0.25));

		if (m_iProbeLog < 6)
		{
			m_iProbeLog++;
			Log(string.Format("probe: from %1 up, hit %2 at %3, parts %4", from, hitOk, hit, m_aParts.Count()));
		}

		array<float> offsets = {0, 0.6, -0.6, 1.2, -1.2};
		foreach (float off : offsets)
		{
			from = floorW + lat * off + Vector(0, 0.3, 0);
			if (!Trace(from, from + Vector(0, m_Cfg.m_fReach, 0), hit, normal))
				continue;

			// the ray came from below, so the surface faces down: the sign of the collider normal is not trusted (inverted shells), only how steep it is
			if (hit[1] - floorW[1] < minHead || Math.AbsFloat(normal[1]) < 0.15)
				continue;

			if (normal[1] > 0)
				normal = normal * -1.0;

			vector under = hit + normal.Normalized() * m_Cfg.m_fHookOffset;
			float height = under[1] - floorW[1];
			if (height < low || height > m_Cfg.m_fMaxHead)
				continue;

			float over = OverFloor(under);
			if (over >= 0 && over < low - 0.05)
				continue;

			node.m_aCand.Insert(under);
			node.m_aCandWall.Insert(false);
		}

		if (!m_Cfg.m_bWallHooks)
			return;

		float wallReach = Math.Min(4.0, m_Cfg.m_fReach);
		array<float> extras = {0.15, 0.7, 1.5};
		foreach (float extra : extras)
		{
			vector src = floorW + Vector(0, low + extra, 0);
			if (Trace(floorW + Vector(0, 0.3, 0), src, hit, normal))
				continue;		// that height is above a low ceiling

			for (int side = 0; side < 2; side++)
			{
				vector rayDir = lat;
				if (side == 1)
					rayDir = lat * -1.0;

				if (!Trace(src, src + rayDir * wallReach, hit, normal))
					continue;

				// the face must look back at the route
				if (vector.Dot(normal, rayDir) > -0.3)
					continue;

				vector onWall = hit + normal.Normalized() * m_Cfg.m_fHookOffset;
				float wallHeight = onWall[1] - floorW[1];
				if (wallHeight < low - 0.1 || wallHeight > m_Cfg.m_fMaxHead)
					continue;

				float wallOver = OverFloor(onWall);
				if (wallOver >= 0 && wallOver < low - 0.1)
					continue;

				node.m_aCand.Insert(onWall);
				node.m_aCandWall.Insert(true);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! True when the span a..b is clear of rock. With m_bClearCheck (port of cave_wire_port.py seg_clear, 2026-12-20): the cable SAGS (m_fSagDip at
	//! mid-span), so the test samples the sagged curve (every 0.15 m) and demands m_fClearMargin of free space to the rock at every sample; that catches
	//! near-misses and concavities whatever their orientation. The engine has no find_nearest: the free-space test at a sample point is a fan of six
	//! short world-axis rays of (margin + 2 cm); any hit inside means the rock is closer than the margin.
	protected bool SpanClear(vector a, vector b)
	{
		vector hit;
		vector normal;
		if (!m_Cfg.m_bClearCheck)
			return !Trace(a, b, hit, normal);

		return SpanClearDip(a, b, m_Cfg.m_fSagDip);
	}

	//------------------------------------------------------------------------------------------------
	//! The sampled clearance test for a span that hangs `sag` m at mid-span
	protected bool SpanClearDip(vector a, vector b, float sag)
	{
		vector hit;
		vector normal;

		array<vector> dirs = {
			Vector(1, 0, 0), Vector(-1, 0, 0),
			Vector(0, 1, 0), Vector(0, -1, 0),
			Vector(0, 0, 1), Vector(0, 0, -1)
		};

		vector d = b - a;
		float len = d.Length();
		int k = 2;
		while (k * 0.15 < len)
			k++;

		float ray = m_Cfg.m_fClearMargin + 0.02;
		float dip = sag * 4.0;
		for (int i = 0; i <= k; i++)
		{
			float t = i * 1.0 / k;
			vector p = a + d * t;
			p[1] = p[1] - dip * t * (1.0 - t);
			for (int r = 0; r < 6; r++)
			{
				if (Trace(p, p + dirs[r] * ray, hit, normal))
					return false;
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	// one polyline of floor points -> runs of hooks
	//------------------------------------------------------------------------------------------------
	//! Position and horizontal direction at arc length s of a polyline (arcs[i] = arc length at poly[i])
	protected void PolyAt(notnull array<vector> poly, notnull array<float> arcs, float s, out vector pos, out vector dir)
	{
		int n = poly.Count();
		if (s <= 0)
		{
			pos = poly[0];
			dir = poly[1] - poly[0];
		}
		else if (s >= arcs[n - 1])
		{
			pos = poly[n - 1];
			dir = poly[n - 1] - poly[n - 2];
		}
		else
		{
			int i = 0;
			while (i < n - 2 && arcs[i + 1] < s)
				i++;

			float seg = arcs[i + 1] - arcs[i];
			float t = 0;
			if (seg > 0.0001)
				t = (s - arcs[i]) / seg;

			pos = poly[i] + (poly[i + 1] - poly[i]) * t;
			dir = poly[i + 1] - poly[i];
		}

		dir[1] = 0;
		if (dir.Length() < 0.0001)
			dir = Vector(0, 0, 1);

		dir.Normalize();
	}

	//------------------------------------------------------------------------------------------------
	//! poly: floor points in world space (at least 2). Fills `runs` with arrays of hook positions (each at least 2 hooks).
	//! 2026-12-21: the hooks are no longer chosen one at a time (that jumped between ceiling and floor in high rooms: 6 m diagonals). Every route point
	//! collects all places the cable could hang from, then the smoothest line through them is picked: little height change, little detour.
	protected void BuildRuns(notnull array<vector> poly, string stance, notnull array<ref array<vector>> runs)
	{
		int n = poly.Count();
		if (n < 2)
			return;

		array<float> arcs = {};
		float total = 0;
		arcs.Insert(0);
		for (int i = 1; i < n; i++)
		{
			total += vector.Distance(poly[i - 1], poly[i]);
			arcs.Insert(total);
		}

		if (total < 0.6)
			return;

		float minHead = HeadFor(stance);
		float clearH = ClearanceOf(stance);
		int steps = 1;
		while (steps < 400 && total / steps > m_Cfg.m_fSpacing)
			steps++;

		array<ref GZ_CaveHookNode> nodes = {};
		for (int k = 0; k <= steps; k++)
			nodes.Insert(MakeNode(poly, arcs, total * k / steps, minHead, clearH));

		// a step of the picked line that passes through rock or hangs too low is banned and the line picked again;
		// every fourth round the stubborn ones also get a route point in the middle
		int rounds = m_Cfg.m_iSubPasses * 2;
		if (rounds < 2)
			rounds = 2;

		for (int round = 0; round < rounds; round++)
		{
			PickLine(nodes);

			array<float> mids = {};
			int bad = 0;
			GZ_CaveHookNode a = null;
			foreach (GZ_CaveHookNode b : nodes)
			{
				if (!b.m_bOk)
					continue;

				if (a && vector.Distance(a.m_vHook, b.m_vHook) <= SpanMax(a, a.m_vHook, b, b.m_vHook) && (!SpanClear(a.m_vHook, b.m_vHook) || SpanLow(a.m_vHook, b.m_vHook, clearH)))
				{
					bad++;
					if (b.m_BanPrev != a)
					{
						b.m_BanPrev = a;
						b.m_aBan.Clear();
					}

					b.m_aBan.Insert(a.m_iPick * 100 + b.m_iPick);
					if (round % 4 == 3 && b.m_fS - a.m_fS >= 0.5)
						mids.Insert((a.m_fS + b.m_fS) * 0.5);
				}

				a = b;
			}

			if (bad == 0)
				break;

			foreach (float midS : mids)
			{
				int at = 0;
				while (at < nodes.Count() && nodes[at].m_fS < midS)
					at++;

				nodes.InsertAt(MakeNode(poly, arcs, midS, minHead, clearH), at);
				m_iExtraHooks++;
			}
		}

		PickLine(nodes);
		AssembleLine(nodes, clearH, runs);
	}

	//------------------------------------------------------------------------------------------------
	//! Longest step between two hooks: long free spans are welcome high up, not at head height
	protected float SpanMax(notnull GZ_CaveHookNode na, vector a, notnull GZ_CaveHookNode nb, vector b)
	{
		if (Math.Min(a[1] - na.m_vFloor[1], b[1] - nb.m_vFloor[1]) >= 3.5)
			return m_Cfg.m_fMaxGap + 4.0;

		return m_Cfg.m_fMaxGap;
	}

	//------------------------------------------------------------------------------------------------
	//! A hook about 2.6 m up is the nicest
	protected float NodeCost(notnull GZ_CaveHookNode node, vector c)
	{
		return 0.4 * Math.AbsFloat(c[1] - node.m_vFloor[1] - 2.6);
	}

	//------------------------------------------------------------------------------------------------
	protected float StepCost(notnull GZ_CaveHookNode na, int ai, notnull GZ_CaveHookNode nb, int bi)
	{
		vector a = na.m_aCand[ai];
		vector b = nb.m_aCand[bi];
		float d = vector.Distance(a, b);
		if (d > SpanMax(na, a, nb, b))
			return 15.0 + d;		// a break in the wire: worse than any sensible detour

		float ds = Math.Max(0.3, nb.m_fS - na.m_fS);
		float dh = Math.AbsFloat((b[1] - nb.m_vFloor[1]) - (a[1] - na.m_vFloor[1]));
		float cost = Math.Max(0, d - ds) + 4.0 * Math.Max(0, dh - 0.4 * ds);
		if (nb.m_BanPrev == na && nb.m_aBan.Contains(ai * 100 + bi))
			cost += 25.0;

		return cost;
	}

	//------------------------------------------------------------------------------------------------
	//! The cheapest line through the candidates (dynamic programming). Nodes without a candidate are left out (m_bOk false).
	protected void PickLine(notnull array<ref GZ_CaveHookNode> nodes)
	{
		array<GZ_CaveHookNode> use = {};
		foreach (GZ_CaveHookNode node : nodes)
		{
			node.m_bOk = false;
			node.m_iPick = -1;
			node.m_aCost.Clear();
			node.m_aBack.Clear();
			if (node.m_aCand.Count() > 0)
				use.Insert(node);
		}

		if (use.IsEmpty())
			return;

		foreach (vector first : use[0].m_aCand)
		{
			use[0].m_aCost.Insert(NodeCost(use[0], first));
			use[0].m_aBack.Insert(-1);
		}

		for (int i = 1; i < use.Count(); i++)
		{
			GZ_CaveHookNode prev = use[i - 1];
			GZ_CaveHookNode cur = use[i];
			for (int bi = 0; bi < cur.m_aCand.Count(); bi++)
			{
				float best = 0;
				int from = -1;
				for (int ai = 0; ai < prev.m_aCand.Count(); ai++)
				{
					float v = prev.m_aCost[ai] + StepCost(prev, ai, cur, bi);
					if (from < 0 || v < best)
					{
						best = v;
						from = ai;
					}
				}

				cur.m_aCost.Insert(best + NodeCost(cur, cur.m_aCand[bi]));
				cur.m_aBack.Insert(from);
			}
		}

		GZ_CaveHookNode last = use[use.Count() - 1];
		int pick = 0;
		for (int c = 1; c < last.m_aCost.Count(); c++)
		{
			if (last.m_aCost[c] < last.m_aCost[pick])
				pick = c;
		}

		for (int u = use.Count() - 1; u >= 0; u--)
		{
			GZ_CaveHookNode chosen = use[u];
			chosen.m_iPick = pick;
			chosen.m_vHook = chosen.m_aCand[pick];
			chosen.m_bOk = true;
			pick = chosen.m_aBack[pick];
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The picked line -> wire runs. A step that is too long, too low or through rock ends the run: a gap is better than a cable across the room.
	protected void AssembleLine(notnull array<ref GZ_CaveHookNode> nodes, float clearH, notnull array<ref array<vector>> runs)
	{
		array<vector> cur = {};
		GZ_CaveHookNode prev = null;
		foreach (GZ_CaveHookNode node : nodes)
		{
			if (!node.m_bOk)
			{
				m_iHooksMissed++;
				continue;
			}

			if (node.m_aCandWall[node.m_iPick])
				m_iWallHooks++;

			if (prev && vector.Distance(prev.m_vHook, node.m_vHook) <= SpanMax(prev, prev.m_vHook, node, node.m_vHook) && !SpanLow(prev.m_vHook, node.m_vHook, clearH))
			{
				if (SpanClear(prev.m_vHook, node.m_vHook))
				{
					cur.Insert(node.m_vHook);
					prev = node;
					continue;
				}

				m_iBlockedSpans++;
				if (m_aBlocked.Count() < 6)
					m_aBlocked.Insert(string.Format("%1 m at %2 (rock inside the sagged span)", vector.Distance(prev.m_vHook, node.m_vHook).ToString(5, 2), V((prev.m_vHook + node.m_vHook) * 0.5)));
			}

			if (cur.Count() >= 2)
				runs.Insert(cur);

			cur = new array<vector>();
			cur.Insert(node.m_vHook);
			prev = node;
		}

		if (cur.Count() >= 2)
			runs.Insert(cur);
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CaveHookNode MakeNode(notnull array<vector> poly, notnull array<float> arcs, float s, float minHead, float clearH)
	{
		GZ_CaveHookNode node = new GZ_CaveHookNode();
		node.m_fS = s;
		vector dir;
		PolyAt(poly, arcs, s, node.m_vFloor, dir);
		node.m_vLat = Vector(-dir[2], 0, dir[0]);
		AddCandidates(node, minHead, clearH);
		return node;
	}

	//------------------------------------------------------------------------------------------------
	// the route of a piece in world space
	//------------------------------------------------------------------------------------------------
	protected void RouteWorld(GZ_CaveWirePiece p, GZ_CaveRoute route, bool reverse, notnull array<vector> poly)
	{
		int n = route.m_aPts.Count();
		for (int i = 0; i < n; i++)
		{
			int idx = i;
			if (reverse)
				idx = n - 1 - i;

			poly.Insert(ToWorld(p.m_Entity, route.m_aPts[idx].m_vPos));
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The best route of a link piece: its only route (A to B)
	protected GZ_CaveRoute LinkRoute(GZ_CaveRoutePiece def)
	{
		if (def.m_aRoutes.Count() == 0)
			return null;

		return def.m_aRoutes[0];
	}

	//------------------------------------------------------------------------------------------------
	//! The link (and which of its sockets) joined at a room outlet: a link socket within the join radius horizontally and 2 m vertically
	protected GZ_CaveWirePiece JoinedLink(GZ_CaveWirePiece room, int outlet)
	{
		vector o = room.m_aSockWorld[outlet];
		foreach (GZ_CaveWirePiece other : m_aPieces)
		{
			if (other.m_Def.m_bRoom)
				continue;

			foreach (vector s : other.m_aSockWorld)
			{
				float dx = s[0] - o[0];
				float dz = s[2] - o[2];
				if (Math.Sqrt(dx * dx + dz * dz) <= m_Cfg.m_fJoinRadius && Math.AbsFloat(s[1] - o[1]) <= 2.0)
					return other;
			}
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	// building
	//------------------------------------------------------------------------------------------------
	//! Builds the wires of one piece; with `rebuildJoined` the rooms that a link is joined to are rebuilt too (their wire depends on the link).
	//! Cave pieces: route data. Timbered tunnel pieces and tunnel rooms (2026-12-21): traced at runtime (BuildCorridorRuns / BuildTRoomRuns).
	bool BuildPiece(IEntity piece, bool rebuildJoined)
	{
		string model = ModelName(piece);
		bool tunnel = IsTunnelPiece(model) && m_Cfg.m_bTunnels;
		GZ_CaveRoutePiece def = null;
		if (!tunnel)
		{
			def = Db(false).Find(model);
			if (!def)
			{
				Log("no route data for '" + model + "' (plug or a piece that is not in " + GZ_CaveRouteDb.FILE + ")");
				return false;
			}
		}

		vector origin = piece.GetOrigin();
		FindPieces(origin, 60.0);
		GZ_CaveWirePiece mine = PieceOf(piece);
		if (!mine)
		{
			Log("piece not found when scanning: " + model);
			return false;
		}

		m_aParts.Clear();
		foreach (GZ_CaveWirePiece p : m_aPieces)
			CollectParts(p.m_Entity);
		m_iProbeLog = 0;
		m_iCrossOpen = 0;
		m_iBelowClear = 0;
		m_iFixedCross = 0;
		m_iMerged = 0;
		m_iThinned = 0;
		m_iPins = 0;
		m_iPinsShort = 0;
		m_iPinsTurned = 0;
		m_aHooked.Clear();

		int deleted = DeleteOwned(mine.m_sOwner);
		int before = m_iWiresMade;
		array<ref array<vector>> runs = {};
		string stance = "S";
		if (tunnel)
		{
			if (mine.m_iKind == 3)
			{
				stance = BuildTRoomRuns(mine, runs);
			}
			else
			{
				stance = "T";
				BuildCorridorRuns(mine, runs);
			}
		}
		else if (!def.m_bRoom)
		{
			stance = BuildLinkRuns(mine, runs);
		}
		else
		{
			stance = BuildRoomRuns(mine, runs);
		}

		// one trunk with branches instead of lines side by side, then long hanging spans where there is room
		MergeRuns(runs);
		foreach (array<vector> thin : runs)
			ThinHooks(thin, ClearanceOf(stance));

		// routing rules: spans that cross an opening are rerouted over the arch, the rest is counted for the log
		CountRuleViolations(runs, mine, stance);

		int layer = 0;
		IEntitySource ownSrc = m_API.EntityToSource(piece);
		if (ownSrc)
			layer = ownSrc.GetLayerID();

		for (int i = 0; i < runs.Count(); i++)
			MakeRun(runs[i], mine.m_sOwner, i, layer, ClearanceOf(stance));

		Log(string.Format("%1 (%2): deleted %3 old wires, made %4 wire entities, %5 spans, route class %6, hooks missing %7, extra hooks %8", model, mine.m_sOwner, deleted, m_iWiresMade - before, m_iSpansMade, stance, m_iHooksMissed, m_iExtraHooks));
		Log(string.Format("   wall hooks %1, blocked spans %2, spacing %3", m_iWallHooks, m_iBlockedSpans, m_Cfg.m_fSpacing.ToString(4, 2)));
		Log(string.Format("   spans across openings %1 (rerouted %2), below clearance %3", m_iCrossOpen, m_iFixedCross, m_iBelowClear));
		Log(string.Format("   rings %1, pins %2 (no rock in reach %3, turned wrong %4)", m_iHooksMade, m_iPins, m_iPinsShort, m_iPinsTurned));
		Log(string.Format("   merged away %1 hook points, left out for long spans %2", m_iMerged, m_iThinned));

		foreach (string blk : m_aBlocked)
			Log("   span still blocked: " + blk);

		if (rebuildJoined && !tunnel && !def.m_bRoom)
		{
			// the rooms that this link is joined to take their wire from it
			array<IEntity> rooms = {};
			foreach (GZ_CaveWirePiece r : m_aPieces)
			{
				if (!r.m_Def.m_bRoom)
					continue;

				for (int o = 0; o < r.m_aSockWorld.Count(); o++)
				{
					if (JoinedLink(r, o) == mine)
					{
						rooms.Insert(r.m_Entity);
						break;
					}
				}
			}

			foreach (IEntity re : rooms)
			{
				GZ_CaveWire sub = new GZ_CaveWire(m_API, m_Cfg);
				sub.BuildPiece(re, false);
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Rebuilds every cave piece within `radius` of a point (links first, rooms after); `skip` is left out
	void RebuildNear(vector pos, float radius, IEntity skip)
	{
		FindPieces(pos, radius);
		array<IEntity> links = {};
		array<IEntity> rooms = {};
		foreach (GZ_CaveWirePiece p : m_aPieces)
		{
			if (p.m_Entity == skip)
				continue;

			if (p.m_Def.m_bRoom)
				rooms.Insert(p.m_Entity);
			else
				links.Insert(p.m_Entity);
		}

		foreach (IEntity l : links)
		{
			GZ_CaveWire sub = new GZ_CaveWire(m_API, m_Cfg);
			sub.BuildPiece(l, false);
		}

		foreach (IEntity r : rooms)
		{
			GZ_CaveWire sub2 = new GZ_CaveWire(m_API, m_Cfg);
			sub2.BuildPiece(r, false);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Link: one wire along its route. Returns the stance letter of the route.
	protected string BuildLinkRuns(GZ_CaveWirePiece mine, notnull array<ref array<vector>> runs)
	{
		GZ_CaveRoute route = LinkRoute(mine.m_Def);
		if (!route || route.m_aPts.Count() < 2)
		{
			Log(mine.m_sName + ": no route in the data");
			return "-";
		}

		array<vector> poly = {};
		RouteWorld(mine, route, false, poly);
		BuildRuns(poly, route.m_sStance, runs);
		return route.m_sStance;
	}

	//------------------------------------------------------------------------------------------------
	//! Room: pair routes between the wired outlets (every outlet, or only those with a link: m_bAllOutlets), or one route outlet -> room centre when there is only one.
	protected string BuildRoomRuns(GZ_CaveWirePiece mine, notnull array<ref array<vector>> runs)
	{
		array<int> wired = {};
		array<GZ_CaveWirePiece> links = {};
		int nOut = mine.m_Def.m_aSocks.Count();
		int nLinked = 0;
		for (int o = 0; o < nOut; o++)
		{
			GZ_CaveWirePiece l = JoinedLink(mine, o);
			if (l)
				nLinked++;

			if (l || m_Cfg.m_bAllOutlets)
			{
				wired.Insert(o);
				links.Insert(l);	// may be null: the room wire then starts / ends at the outlet itself
			}
		}

		Log(string.Format("%1: %2 outlets, %3 with a link, %4 wired", mine.m_sName, nOut, nLinked, wired.Count()));
		if (wired.Count() == 0)
		{
			Log(mine.m_sName + ": no link joined, no wire ('Rooms: wire every outlet' is off)");
			return "-";
		}

		string stanceUsed = "S";
		if (wired.Count() == 1)
		{
			string id = mine.m_Def.m_aSocks[wired[0]].m_sId;
			GZ_CaveRoute stub = mine.m_Def.FindRoute(id, "C");
			if (stub)
				stanceUsed = BuildRoomRoute(mine, stub, id, wired[0], links[0], -1, null, runs);
			else
				Log(mine.m_sName + ": no route outlet " + id + " to centre");

			return stanceUsed;
		}

		for (int j = 0; j < wired.Count() - 1; j++)
		{
			string idA = mine.m_Def.m_aSocks[wired[j]].m_sId;
			string idB = mine.m_Def.m_aSocks[wired[j + 1]].m_sId;
			GZ_CaveRoute route = mine.m_Def.FindRoute(idA, idB);
			if (route)
			{
				stanceUsed = BuildRoomRoute(mine, route, idA, wired[j], links[j], wired[j + 1], links[j + 1], runs);
				continue;
			}

			// no walkable route between the two (split levels): take the further one to the room centre instead
			GZ_CaveRoute toCentre = mine.m_Def.FindRoute(idB, "C");
			if (toCentre)
				stanceUsed = BuildRoomRoute(mine, toCentre, idB, wired[j + 1], links[j + 1], -1, null, runs);
			else
				Log(mine.m_sName + ": no route between outlets " + idA + " and " + idB);
		}

		return stanceUsed;
	}

	//------------------------------------------------------------------------------------------------
	//! One room route in world space, start (and end) trimmed where it runs beside the link's own wire, joined to the link wire's end. startId: the outlet the polyline should START at.
	protected string BuildRoomRoute(GZ_CaveWirePiece mine, GZ_CaveRoute route, string startId, int startOutlet, GZ_CaveWirePiece startLink, int endOutlet, GZ_CaveWirePiece endLink, notnull array<ref array<vector>> runs)
	{
		array<vector> poly = {};
		RouteWorld(mine, route, route.m_sFrom != startId, poly);

		// link wires in world space (the end points and the polyline to trim against)
		array<vector> startPoly = {};
		if (startLink)
			LinkPolyline(startLink, startPoly);

		array<vector> endPoly = {};
		if (endLink)
			LinkPolyline(endLink, endPoly);

		TrimAgainst(poly, startPoly, false);
		TrimAgainst(poly, endPoly, true);

		if (startPoly.Count() > 0)
		{
			vector e0 = LinkEndNear(startPoly, mine.m_aSockWorld[startOutlet]);
			poly.InsertAt(e0, 0);
		}

		if (endPoly.Count() > 0 && endOutlet >= 0)
		{
			vector e1 = LinkEndNear(endPoly, mine.m_aSockWorld[endOutlet]);
			poly.Insert(e1);
		}

		array<ref array<vector>> routeRuns = {};
		BuildRuns(poly, route.m_sStance, routeRuns);
		AttachEnd(routeRuns, startLink, true);
		if (endLink && endOutlet >= 0)
			AttachEnd(routeRuns, endLink, false);

		foreach (array<vector> rr : routeRuns)
			runs.Insert(rr);

		return route.m_sStance;
	}

	//------------------------------------------------------------------------------------------------
	//! The room wire starts / ends AT the end hook of the link wire: when the point above the link tip had no usable ceiling, the first hook of the room run is somewhere else, so the link's
	//! end hook is added to the room run (when it is within 6 m and the line is free; else a warning says the wire is not joined there)
	protected void AttachEnd(notnull array<ref array<vector>> roomRuns, GZ_CaveWirePiece link, bool atStart)
	{
		if (!link || roomRuns.Count() == 0)
			return;

		GZ_CaveRoute lr = LinkRoute(link.m_Def);
		if (!lr)
			return;

		array<vector> lpoly = {};
		RouteWorld(link, lr, false, lpoly);
		array<ref array<vector>> linkRuns = {};
		BuildRuns(lpoly, lr.m_sStance, linkRuns);
		if (linkRuns.Count() == 0)
			return;

		array<vector> run;
		vector mine;
		if (atStart)
		{
			run = roomRuns[0];
			mine = run[0];
		}
		else
		{
			run = roomRuns[roomRuns.Count() - 1];
			mine = run[run.Count() - 1];
		}

		vector best = linkRuns[0][0];
		float bestD = 1000000;
		foreach (array<vector> lrun : linkRuns)
		{
			vector first = lrun[0];
			vector last = lrun[lrun.Count() - 1];
			if (vector.Distance(first, mine) < bestD)
			{
				bestD = vector.Distance(first, mine);
				best = first;
			}

			if (vector.Distance(last, mine) < bestD)
			{
				bestD = vector.Distance(last, mine);
				best = last;
			}
		}

		if (bestD < 0.05)
			return;

		if (bestD <= 6.0 && SpanClear(best, mine))
		{
			if (atStart)
				run.InsertAt(best, 0);
			else
				run.Insert(best);

			Log(string.Format("   room wire joined to the link wire end (%1 m span)", bestD.ToString(5, 2)));
		}
		else
		{
			Log(string.Format("   WARNING: the room wire end is %1 m from the link wire end and not joined (%2)", bestD.ToString(5, 2), "rock in between or too far"));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void LinkPolyline(GZ_CaveWirePiece link, notnull array<vector> poly)
	{
		GZ_CaveRoute r = LinkRoute(link.m_Def);
		if (r)
			RouteWorld(link, r, false, poly);
	}

	//------------------------------------------------------------------------------------------------
	//! The end point of a link polyline that is nearer to a world point
	protected vector LinkEndNear(notnull array<vector> poly, vector p)
	{
		vector a = poly[0];
		vector b = poly[poly.Count() - 1];
		if (vector.Distance(p, a) <= vector.Distance(p, b))
			return a;

		return b;
	}

	//------------------------------------------------------------------------------------------------
	//! Cuts points off one end of `poly` while they lie within 1.2 m (horizontally) of the link polyline, at most 8 m of route, always keeping 2 points
	protected void TrimAgainst(notnull array<vector> poly, notnull array<vector> link, bool fromEnd)
	{
		if (link.Count() < 2)
			return;

		float cut = 0;
		while (poly.Count() > 2 && cut < 8.0)
		{
			int idx = 0;
			int nxt = 1;
			if (fromEnd)
			{
				idx = poly.Count() - 1;
				nxt = idx - 1;
			}

			if (DistXZToPoly(poly[idx], link) > 1.2)
				break;

			cut += vector.Distance(poly[idx], poly[nxt]);
			poly.Remove(idx);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Editor trace battery (2026-12-20 debugging: every probe ray missed, ENTS with the include list and ENTS over the whole world alike).
	//! Traces up and down from the piece origin with every flag combination and logs the fractions. Reading it:
	//! ENTS hit but the include list misses -> the collider sits on a child entity the list does not cover;
	//! ENTS misses everywhere but WORLD hits -> the pieces have no collision the editor trace can see (FBX import / UTM naming);
	//! everything misses -> this world is not traceable from here at all (wrong BaseWorld).
	void TraceDiagnostics(IEntity piece)
	{
		if (!piece)
			return;

		vector o = piece.GetOrigin();
		m_aParts.Clear();
		CollectParts(piece);
		Log(string.Format("diag: piece %1 at %2, parts collected %3, piece has world %4, api world %5",
			ModelName(piece), o.ToString(3), m_aParts.Count(), piece.GetWorld() != null, m_World != null));

		array<int> flagsList = {TraceFlags.ENTS, TraceFlags.WORLD, TraceFlags.ENTS | TraceFlags.WORLD};
		foreach (int fl : flagsList)
		{
			TraceParam up = new TraceParam();
			up.Start = o + Vector(0, 0.3, 0);
			up.End = o + Vector(0, 25, 0);
			up.Flags = fl;
			up.IncludeArray = m_aParts;
			float f1 = m_World.TraceMove(up, null);

			TraceParam all = new TraceParam();
			all.Start = up.Start;
			all.End = up.End;
			all.Flags = fl;
			float f2 = m_World.TraceMove(all, null);

			TraceParam down = new TraceParam();
			down.Start = o + Vector(0, 25, 0);
			down.End = o + Vector(0, 0.3, 0);
			down.Flags = fl;
			float f3 = m_World.TraceMove(down, null);

			Log(string.Format("diag: flags %1, up 25 m: include frac %2, whole world frac %3, down frac %4",
				fl, f1.ToString(4, 3), f2.ToString(4, 3), f3.ToString(4, 3)));
		}
	}

	//------------------------------------------------------------------------------------------------
	// tunnel corridors and rooms, traced at runtime (2026-12-21; no route file)
	//------------------------------------------------------------------------------------------------
	//! The floor below a point (ray down); out false: no floor found, the caller decides
	protected bool FloorBelow(vector p, float reach, out float floorY)
	{
		vector hit;
		vector normal;
		if (!Trace(p + Vector(0, 0.3, 0), p + Vector(0, 0.3 - reach, 0), hit, normal))
			return false;

		floorY = hit[1];
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The joint floor below a tunnel socket (the catalog sockets sit 1 m above it)
	protected vector FloorAtSocket(vector sockW)
	{
		float floorY;
		if (!FloorBelow(sockW, 3.0, floorY))
			return Vector(sockW[0], sockW[1] - 1.0, sockW[2]);

		return Vector(sockW[0], floorY, sockW[2]);
	}

	//------------------------------------------------------------------------------------------------
	//! The centre of the passage at `p` (walked with forward `fwd`): the middle between the two walls, at the floor.
	//! out false: no floor there at all
	protected bool CorridorCentre(vector p, vector fwd, out vector centre)
	{
		vector lat = RightOf(fwd);
		vector src = p + Vector(0, 0.9, 0);
		vector hit;
		vector normal;
		vector centreXZ = p;
		bool okL = Trace(src, src + lat * -3.0, hit, normal);
		vector hitL = hit;
		bool okR = Trace(src, src + lat * 3.0, hit, normal);
		if (okL && okR)
			centreXZ = (hitL + hit) * 0.5;

		float floorY;
		if (!FloorBelow(centreXZ, 4.0, floorY))
			return false;

		centre = Vector(centreXZ[0], floorY, centreXZ[2]);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Walks the piece from joint floor A to joint floor B: goal-guided corridor following (walls and floor found
	//! with rays; candidates fanned around the direction to the goal, the one that stays in the passage and keeps
	//! going toward the goal wins). out false: stuck, the caller falls back to the straight line.
	protected bool FollowCorridor(vector floorA, vector floorB, notnull array<vector> poly)
	{
		poly.Clear();
		poly.Insert(floorA);
		vector pos = floorA;
		vector goal = floorB;
		float step = 0.6;
		for (int guard = 0; guard < 120; guard++)
		{
			vector toGoal = goal - pos;
			toGoal[1] = 0;
			if (toGoal.Length() < 0.7)
				break;

			toGoal.Normalize();
			vector best = vector.Zero;
			float bestDot = -2;
			for (int ang = -60; ang <= 60; ang += 12)
			{
				vector cand = GZ_TunnelGrower.Rot(toGoal, ang);
				vector centre;
				if (!CorridorCentre(pos + cand * step, cand, centre))
					continue;

				// headroom: the ring is 2.2 m, necks are a little lower, so 1.6 m keeps the follower on the floor
				vector hit;
				vector normal;
				if (!Trace(centre + Vector(0, 0.3, 0), centre + Vector(0, 4.3, 0), hit, normal))
					continue;

				if (hit[1] - centre[1] < 1.6)
					continue;

				vector move = centre - pos;
				move[1] = 0;
				if (move.Length() < 0.05)
					continue;

				move.Normalize();
				float dot = move[0] * toGoal[0] + move[2] * toGoal[2];
				if (dot < -0.1)
					continue;			// no turning away from the joint it is walking to

				if (dot > bestDot)
				{
					bestDot = dot;
					best = centre;
				}
			}

			if (bestDot <= -2)
			{
				Log("corridor follower stuck at " + V(pos) + " (goal " + V(goal) + ")");
				return false;
			}

			pos = best;
			poly.Insert(pos);
		}

		poly.Insert(floorB);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The lamp children of a piece (TT_Sup_Lamp on a frame, Pow_Lamp in a tunnel room), any depth
	protected void LampChildren(IEntity e, notnull array<IEntity> lamps)
	{
		IEntity child = e.GetChildren();
		while (child)
		{
			string childName = "";
			EntityPrefabData data = child.GetPrefabData();
			if (data)
				childName = data.GetPrefabName();

			if (childName.Contains("Lamp"))
				lamps.Insert(child);

			LampChildren(child, lamps);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The pin spot of a joint: exactly the old cable's place, CABLE_X off the middle, CABLE_Z up (kept so the
	//! neighbours, the rooms' junction boxes and the lamp feeds meet). Not pulled in to a wall, not clamped to the
	//! ceiling: this IS the convention (the first span's sag check reports anything that really blocks it).
	protected vector PinSpot(vector floorJoint, vector fwd, float sideSign)
	{
		return floorJoint + RightOf(fwd) * (m_Cfg.m_fJointX * sideSign) + Vector(0, m_Cfg.m_fJointZ, 0);
	}

	//------------------------------------------------------------------------------------------------
	//! A joint is shared by two pieces and each piece ends its own wire at the joint pin. When the two pins do not
	//! coincide exactly (walk direction, side convention) the joint's adapter shows TWO wires. So the end pin is
	//! snapped onto the nearest end point of another piece's wire: whichever of the two is placed later snaps, and
	//! the pair meets in ONE point. Logs what it found, so a joint that stayed doubled can be looked up.
	protected void SnapJointPin(notnull array<vector> cable, int idx, GZ_CaveWirePiece mine)
	{
		vector pin = cable[idx];
		vector best = pin;
		float bestD = -1;
		string own = NAME_PREFIX + mine.m_sOwner + "_";
		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src)
				continue;

			string name = src.GetName();
			if (name.Length() <= NAME_PREFIX.Length() || name.IndexOf(NAME_PREFIX) != 0)
				continue;

			if (name.IndexOf(own) == 0)
				continue;		// my own wires and hook meshes

			IEntity e = m_API.SourceToEntity(src);
			if (!e)
				continue;

			// a wire's origin is its first hook; the hook MESHES sit at every hook; the cables' end points are read
			// back for the case the hook meshes are off
			array<vector> pts = { e.GetOrigin() };
			BaseContainerList cables = src.GetObjectArray("Cables");
			if (cables)
			{
				vector mat[4];
				e.GetWorldTransform(mat);
				for (int c = 0; c < cables.Count(); c++)
				{
					BaseContainer cb = cables.Get(c);
					vector a;
					vector b;
					if (cb.Get("StartPoint", a))
						pts.Insert(mat[0] * a[0] + mat[1] * a[1] + mat[2] * a[2] + mat[3]);
					if (cb.Get("EndPoint", b))
						pts.Insert(mat[0] * b[0] + mat[1] * b[1] + mat[2] * b[2] + mat[3]);
				}
			}

			foreach (vector p : pts)
			{
				float d = vector.Distance(p, pin);
				if (bestD < 0 || d < bestD)
				{
					bestD = d;
					best = p;
				}
			}
		}

		if (bestD < 0 || bestD > 0.8)
		{
			Log(string.Format("   joint %1: no neighbour wire yet (this end snaps when the neighbour is placed)", V(pin)));
			return;
		}

		if (bestD < 0.03)
		{
			Log(string.Format("   joint %1: continuous with the neighbour's wire", V(pin)));
			return;
		}

		cable[idx] = best;
		Log(string.Format("   joint %1: snapped onto the neighbour's wire end %2 m away (two wires would have shown here)", V(pin), bestD.ToString(5, 2)));
	}

	//------------------------------------------------------------------------------------------------
	//! Corridor piece: the cable polyline along one wall, then the shared anchor assembly (hooks, sag checks, rules)
	protected void BuildCorridorRuns(GZ_CaveWirePiece mine, notnull array<ref array<vector>> runs)
	{
		GZ_TunnelPieceDef def = mine.m_TDef;
		if (!def)
		{
			Log(mine.m_sName + ": no tunnel catalog def");
			return;
		}

		array<vector> socks = {};
		foreach (GZ_TunnelSocketDef s : def.m_aSockets)
		{
			if (s.m_iRole != GZ_TunnelRole.PATH)
				continue;

			socks.Insert(s.m_vPos);
		}

		if (socks.Count() < 2)
		{
			Log(mine.m_sName + ": fewer than two PATH sockets, no wire");
			return;
		}

		// A: the socket at the piece's own origin, B: the other (the same reading as GZ_TunnelTimber.Choose)
		int a = 0;
		if (socks[1].Length() < socks[0].Length())
			a = 1;

		int b = 1 - a;
		vector floorA = FloorAtSocket(ToWorld(mine.m_Entity, socks[a]));
		vector floorB = FloorAtSocket(ToWorld(mine.m_Entity, socks[b]));

		array<vector> poly = {};
		if (!FollowCorridor(floorA, floorB, poly))
		{
			Log("   WARNING: corridor not walked, straight line " + V(floorA) + " -> " + V(floorB));
			poly.Clear();
			poly.Insert(floorA);
			poly.Insert(floorB);
		}

		int side = TunnelSide(mine.m_sName);
		if (m_Cfg.m_bTunnelsFlipSide)
			side = 1 - side;

		float sideSign = -1.0;
		if (side == 0)
			sideSign = 1.0;

		// the cable points along the walked line: CABLE_X off the middle, pulled in where a neck's wall comes closer,
		// clamped under the ceiling; the ends are pinned to the joint convention exactly
		array<vector> cable = {};
		array<vector> sides = {};
		for (int i = 0; i < poly.Count(); i++)
		{
			vector dir;
			if (poly.Count() < 2)
				dir = Vector(0, 0, 1);
			else if (i == 0)
				dir = poly[1] - poly[0];
			else if (i == poly.Count() - 1)
				dir = poly[i] - poly[i - 1];
			else
				dir = poly[i + 1] - poly[i - 1];

			dir[1] = 0;
			if (dir.Length() < 0.0001)
				dir = Vector(0, 0, 1);

			dir.Normalize();
			vector sideV = RightOf(dir) * sideSign;
			vector src = poly[i] + Vector(0, 1.0, 0);
			vector hit;
			vector normal;
			float offset = m_Cfg.m_fJointX;
			if (Trace(src, src + sideV * 3.0, hit, normal))
				offset = Math.Min(offset, Math.Max(0.25, vector.Distance(src, hit) - 0.05));

			float y = poly[i][1] + m_Cfg.m_fJointZ;
			if (Trace(poly[i] + Vector(0, 0.3, 0), poly[i] + Vector(0, 0.3, 0) + Vector(0, m_Cfg.m_fJointZ + 0.7, 0), hit, normal))
				y = Math.Min(y, hit[1] - 0.2);

			cable.Insert(Vector(poly[i][0] + sideV[0] * offset, y, poly[i][2] + sideV[2] * offset));
			sides.Insert(sideV);
		}

		if (poly.Count() >= 2)
		{
			vector fwdA = poly[1] - poly[0];
			fwdA[1] = 0;
			fwdA.Normalize();
			vector fwdB = poly[poly.Count() - 1] - poly[poly.Count() - 2];
			fwdB[1] = 0;
			fwdB.Normalize();
			cable[0] = PinSpot(floorA, fwdA, sideSign);
			cable[cable.Count() - 1] = PinSpot(floorB, fwdB, sideSign);

			// both ends sit at joints shared with the neighbours: snap them onto the neighbours' wire ends
			SnapJointPin(cable, 0, mine);
			SnapJointPin(cable, cable.Count() - 1, mine);
		}

		// the lamp's own feed (TT_Sup_Lamp) ends at the cable's usual place at its station: a node exactly there
		array<IEntity> lamps = {};
		LampChildren(mine.m_Entity, lamps);
		foreach (IEntity lamp : lamps)
		{
			vector lampPos = lamp.GetOrigin();
			// the projection of the lamp onto the cable line, between its two nearest points
			int nearest = 0;
			float bestD = 1000000;
			for (int c = 0; c < cable.Count(); c++)
			{
				float dx = lampPos[0] - cable[c][0];
				float dz = lampPos[2] - cable[c][2];
				float d = Math.Sqrt(dx * dx + dz * dz);
				if (d < bestD)
				{
					bestD = d;
					nearest = c;
				}
			}

			int segA = nearest;
			int segB = nearest + 1;
			if (segB >= cable.Count())
			{
				segA = nearest - 1;
				segB = nearest;
			}

			if (segA < 0)
				continue;

			vector va = cable[segA];
			vector vb = cable[segB];
			vector ab = vb - va;
			float abLen = ab.Length();
			float t = 0;
			if (abLen > 0.001)
			{
				vector ap = lampPos - va;
				t = Math.Clamp((ap[0] * ab[0] + ap[2] * ab[2]) / (abLen * abLen), 0, 1);
			}

			vector proj = va + ab * t;
			proj[1] = va[1] + (vb[1] - va[1]) * t;
			cable.InsertAt(proj, segB);
			sides.InsertAt(sides[segB], segB);
			Log(string.Format("   lamp station at %1 (lamp %2 m off the line)", V(proj), bestD.ToString(5, 2)));
		}

		RunsFromAnchors(cable, sides, m_Cfg.m_fHeadClearTunnel, runs);
	}

	//------------------------------------------------------------------------------------------------
	//! Tunnel room: every outlet gets BOTH cable spots (one per wall) joined by a hop over the doorframe arch, and the
	//! line is chained through the room's lamps (their feed goes away with the TT_Pow_<room> cable model, so the line
	//! has to reach them). Anchors in outlet order, lamps of an outlet after its spots, nearest first.
	protected string BuildTRoomRuns(GZ_CaveWirePiece mine, notnull array<ref array<vector>> runs)
	{
		GZ_TunnelPieceDef def = mine.m_TDef;
		if (!def)
		{
			Log(mine.m_sName + ": no tunnel catalog def");
			return "S";
		}

		int nOut = def.m_aSockets.Count();
		if (nOut == 0)
		{
			Log(mine.m_sName + ": no outlets, no wire");
			return "S";
		}

		// the lamps, each assigned to its nearest outlet
		array<IEntity> lamps = {};
		LampChildren(mine.m_Entity, lamps);
		array<ref array<IEntity>> perOutlet = {};
		for (int o = 0; o < nOut; o++)
			perOutlet.Insert(new array<IEntity>());

		foreach (IEntity lamp : lamps)
		{
			vector lp = lamp.GetOrigin();
			int best = 0;
			float bestD = 1000000;
			for (int o2 = 0; o2 < nOut; o2++)
			{
				vector s = mine.m_aSockWorld[o2];
				float dxa = lp[0] - s[0];
				float dza = lp[2] - s[2];
				float d = Math.Sqrt(dxa * dxa + dza * dza);
				if (d < bestD)
				{
					bestD = d;
					best = o2;
				}
			}

			perOutlet[best].Insert(lamp);
		}

		array<vector> anchors = {};
		array<vector> sides = {};
		for (int o = 0; o < nOut; o++)
		{
			vector sockW = mine.m_aSockWorld[o];
			vector into = mine.m_aSockIntoWorld[o];
			vector lat = RightOf(into);
			vector floor = FloorAtSocket(sockW);
			float spotY = Math.Max(sockW[1] + (m_Cfg.m_fJointZ - 1.0), floor[1] + m_Cfg.m_fJointZ);

			// both spots of the joint convention, one per wall
			anchors.Insert(Vector(sockW[0] + lat[0] * m_Cfg.m_fJointX, spotY, sockW[2] + lat[2] * m_Cfg.m_fJointX));
			sides.Insert(lat);
			anchors.Insert(Vector(sockW[0] - lat[0] * m_Cfg.m_fJointX, spotY, sockW[2] - lat[2] * m_Cfg.m_fJointX));
			sides.Insert(lat * -1.0);

			// the hop over the doorframe arch (ceiling-hooked), so either wall's neighbour connects
			vector hit;
			vector normal;
			float topY = sockW[1] + 1.2;
			if (Trace(sockW + Vector(0, 0.2, 0), sockW + Vector(0, 8, 0), hit, normal))
				topY = Math.Max(sockW[1] + 0.4, hit[1] - 0.15);

			anchors.Insert(Vector(sockW[0], topY, sockW[2]));
			sides.Insert(vector.Zero);

			// the lamps of this outlet, nearest first: the anchor sits just off the lamp, into the room
			array<IEntity> outs = perOutlet[o];
			for (int n = 0; n < outs.Count(); n++)
			{
				for (int m = n + 1; m < outs.Count(); m++)
				{
					vector pn = outs[n].GetOrigin();
					vector pm = outs[m].GetOrigin();
					if (vector.Distance(pm, sockW) < vector.Distance(pn, sockW))
					{
						IEntity swap = outs[n];
						outs[n] = outs[m];
						outs[m] = swap;
					}
				}
			}

			foreach (IEntity lamp : outs)
			{
				vector lp = lamp.GetOrigin();
				vector intoRoom = vector.Zero;
				for (int ang = 0; ang < 360; ang += 45)
				{
					vector cand = GZ_TunnelGrower.Rot(Vector(1, 0, 0), ang);
					vector hit2;
					vector normal2;
					if (!Trace(lp + cand * 0.05, lp + cand * 0.45, hit2, normal2))
					{
						intoRoom = cand;
						break;
					}
				}

				vector offLamp = vector.Zero;
				vector lampSide = vector.Zero;
				if (intoRoom.Length() > 0.01)
				{
					offLamp = intoRoom * 0.12;
					lampSide = intoRoom * -1.0;
				}
				
				anchors.Insert(lp + offLamp);
				sides.Insert(lampSide);
			}
		}

		Log(string.Format("%1: %2 outlets, %3 lamps on the line", mine.m_sName, nOut, lamps.Count()));
		RunsFromAnchors(anchors, sides, m_Cfg.m_fHeadClearTunnel, runs);
		return "T";		// the tunnel clearance (the outlet pins sit at the Joint height, below the standing clearance)
	}

	//------------------------------------------------------------------------------------------------
	//! One hook for an anchor point: first toward `side` (the cable wall of a corridor, the wall behind a lamp),
	//! then the ceiling above, then any surface near (rooms). out false: nothing to hang from within reach.
	protected bool AnchorHook(vector point, vector side, out vector hook)
	{
		vector hit;
		vector normal;

		// the wall the cable runs along (side given): the face must look back at the point
		if (side.Length() > 0.01)
		{
			vector src = point;
			if (Trace(src, src + side * 1.5, hit, normal))
			{
				float sideFace = normal[0] * side[0] + normal[1] * side[1] + normal[2] * side[2];
				if (sideFace < 0)
				{
					normal = normal * -1.0;
					sideFace = -sideFace;
				}

				if (sideFace > 0.3)
				{
					hook = hit + normal * m_Cfg.m_fHookOffset;
					return true;
				}
			}
		}

		// the ceiling above the point
		if (Trace(point + Vector(0, 0.05, 0), point + Vector(0, 3.0, 0), hit, normal))
		{
			if (normal[1] > 0)
				normal = normal * -1.0;

			hook = hit + normal * m_Cfg.m_fHookOffset;
			return true;
		}

		// any surface near (a room's arch hop, a lamp bracket): the first of six short rays
		array<vector> dirs = {
			Vector(0, 1, 0),
			Vector(1, 0, 0), Vector(-1, 0, 0), Vector(0, 0, 1), Vector(0, 0, -1),
			Vector(0, -1, 0)
		};

		foreach (vector d : dirs)
		{
			if (Trace(point + d * 0.02, point + d * 0.9, hit, normal))
			{
				float face = normal[0] * d[0] + normal[1] * d[1] + normal[2] * d[2];
				if (face < 0)
					normal = normal * -1.0;

				hook = hit + normal * m_Cfg.m_fHookOffset;
				return true;
			}
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! A 3D anchor polyline (cable wall of a corridor, spots / arch hops / lamps of a room) -> runs of hooks.
	//! Hooks every Hook spacing (every Climb spacing on a climb, rule 3), sag-aware rock checks with subdivision,
	//! head-clearance checks with subdivision (rule 2), short free gaps bridged, the rest splits the wire.
	protected void RunsFromAnchors(notnull array<vector> anchors, notnull array<vector> sides, float clearH, notnull array<ref array<vector>> runs)
	{
		if (anchors.Count() < 2)
			return;

		// arc lengths
		array<float> arcs = {};
		float total = 0;
		arcs.Insert(0);
		for (int i = 1; i < anchors.Count(); i++)
		{
			total += vector.Distance(anchors[i - 1], anchors[i]);
			arcs.Insert(total);
		}

		if (total < 0.3)
			return;

		// nodes along the anchors; a climb (more than 0.25 m up over less than 1 m) gets the closer Climb spacing
		array<ref GZ_CaveHookNode> nodes = {};
		for (int i = 0; i < anchors.Count() - 1; i++)
		{
			float seg = arcs[i + 1] - arcs[i];
			float spacing = m_Cfg.m_fSpacing;
			if (seg < 1.0 && Math.AbsFloat(anchors[i + 1][1] - anchors[i][1]) > 0.25)
				spacing = Math.Min(spacing, m_Cfg.m_fClimbSpacing);

			int steps = 1;
			while (steps * spacing < seg)
				steps++;
			for (int k = 0; k < steps; k++)
			{
				float t = k * 1.0 / steps;
				vector pos = anchors[i] + (anchors[i + 1] - anchors[i]) * t;
				vector side = vector.Zero;
				if (sides[i].Length() > 0.01)
					side = sides[i];
				else if (sides[i + 1].Length() > 0.01)
					side = sides[i + 1];
				GZ_CaveHookNode node = new GZ_CaveHookNode();
				node.m_fS = arcs[i] + seg * t;
				node.m_vFloor = pos;
				node.m_bOk = AnchorHook(pos, side, node.m_vHook);
				nodes.Insert(node);
			}
		}

		GZ_CaveHookNode last = new GZ_CaveHookNode();
		last.m_fS = total;
		last.m_vFloor = anchors[anchors.Count() - 1];
		vector lastSide = sides[sides.Count() - 1];
		last.m_bOk = AnchorHook(last.m_vFloor, lastSide, last.m_vHook);
		nodes.Insert(last);

		SubdivideNodes(nodes, clearH);

		// runs: hooks that follow each other; a gap is bridged when it is short and free, else it splits the wire
		AssembleRuns(nodes, runs);
	}

	//------------------------------------------------------------------------------------------------
	//! Subdivision on blocked spans (rock inside the sagged span) and on clearance violations (the sagged span dips
	//! below clearH over the floor below it); a new node in the middle of the bad span, up to Subdivision passes.
	protected void SubdivideNodes(notnull array<ref GZ_CaveHookNode> nodes, float clearH)
	{
		for (int pass = 0; pass < m_Cfg.m_iSubPasses; pass++)
		{
			int added = 0;
			for (int j = nodes.Count() - 2; j >= 0; j--)
			{
				GZ_CaveHookNode a = nodes[j];
				GZ_CaveHookNode b = nodes[j + 1];
				if (!a.m_bOk || !b.m_bOk)
					continue;

				if (b.m_fS - a.m_fS < 0.5)
					continue;

				bool rockBlocked = !SpanClear(a.m_vHook, b.m_vHook);
				float lowY = 0;
				vector lowP = vector.Zero;
				bool clearViolation = false;
				if (!rockBlocked)
				{
					// rule 2: the lowest point of the sagged span above clearH over the floor below it
					// (a passage whose ceiling is lower than the clearance is exempt: the line is tight at the ceiling)
					float floorY;
					LowestOfSpan(a.m_vHook, b.m_vHook, lowY, lowP);
					if (!(m_Cfg.m_fSagDip <= 0 || !FloorBelow(lowP, 6.0, floorY) || lowY - floorY >= clearH) && clearH > 0.01)
					{
						vector hit;
						vector normal;
						float ceilY = lowY + 3.0;
						if (Trace(lowP + Vector(0, 0.05, 0), lowP + Vector(0, 8, 0), hit, normal))
							ceilY = hit[1];

						clearViolation = ceilY - floorY >= clearH + m_Cfg.m_fSagDip + 0.1;
					}
				}

				if (!rockBlocked && !clearViolation)
					continue;

				// a node in the middle; on a clearance violation it is pulled up first (toward the needed height)
				GZ_CaveHookNode mid = new GZ_CaveHookNode();
				mid.m_fS = (a.m_fS + b.m_fS) * 0.5;
				mid.m_vFloor = (a.m_vFloor + b.m_vFloor) * 0.5;
				if (clearViolation)
				{
					float floorMid;
					if (FloorBelow(mid.m_vFloor, 6.0, floorMid))
					{
						float want = clearH + m_Cfg.m_fSagDip - (mid.m_vFloor[1] - floorMid);
						if (want > 0)
							mid.m_vFloor[1] = mid.m_vFloor[1] + Math.Min(0.6, want);
					}
				}

				vector side = vector.Zero;		// generic hook search (wall of the corridor, ceiling, any surface near)

				if (!AnchorHook(mid.m_vFloor, side, mid.m_vHook))
				{
					// nothing near the chord: try the ceiling above the middle of the floor
					vector hit;
					vector normal;
					if (Trace(mid.m_vFloor + Vector(0, 0.1, 0), mid.m_vFloor + Vector(0, 6.0, 0), hit, normal))
					{
						mid.m_vHook = hit + Vector(0, -m_Cfg.m_fHookOffset, 0);
						mid.m_bOk = true;
					}
				}
				else
				{
					mid.m_bOk = true;
				}

				if (!mid.m_bOk)
					continue;

				nodes.InsertAt(mid, j + 1);
				added++;
				m_iExtraHooks++;
			}

			if (added == 0)
				break;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The lowest point of the sagged span a..b (the sag curve the clearance test in SpanClear assumes)
	protected void LowestOfSpan(vector a, vector b, out float lowY, out vector lowP)
	{
		vector d = b - a;
		float len = d.Length();
		float dip = m_Cfg.m_fSagDip * 4.0;
		lowY = a[1];
		lowP = a;
		int k = 2;
		while (k * 0.15 < len)
			k++;

		for (int i = 0; i <= k; i++)
		{
			float t = i * 1.0 / k;
			vector p = a + d * t;
			p[1] = p[1] - dip * t * (1.0 - t);
			if (p[1] < lowY || i == 0)
			{
				lowY = p[1];
				lowP = p;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Nodes -> runs (the same bridge / split logic as BuildRuns, for the anchor-based flows)
	protected void AssembleRuns(notnull array<ref GZ_CaveHookNode> nodes, notnull array<ref array<vector>> runs)
	{
		array<vector> cur = {};
		int lastOk = -1;
		for (int m = 0; m < nodes.Count(); m++)
		{
			GZ_CaveHookNode node = nodes[m];
			if (!node.m_bOk)
			{
				m_iHooksMissed++;
				continue;
			}

			if (cur.Count() == 0)
			{
				cur.Insert(node.m_vHook);
				lastOk = m;
				continue;
			}

			if (lastOk == m - 1)
			{
				cur.Insert(node.m_vHook);
			}
			else
			{
				vector prev = cur[cur.Count() - 1];
				if (vector.Distance(prev, node.m_vHook) <= m_Cfg.m_fMaxGap && SpanClear(prev, node.m_vHook))
				{
					cur.Insert(node.m_vHook);
				}
				else
				{
					if (!SpanClear(prev, node.m_vHook))
					{
						m_iBlockedSpans++;
						if (m_aBlocked.Count() < 6)
							m_aBlocked.Insert(string.Format("%1 m at %2 (rock inside the sagged span)", vector.Distance(prev, node.m_vHook).ToString(5, 2), V((prev + node.m_vHook) * 0.5)));
					}

					if (cur.Count() >= 2)
						runs.Insert(cur);

					cur = new array<vector>();
					cur.Insert(node.m_vHook);
				}
			}

			lastOk = m;
		}

		if (cur.Count() >= 2)
			runs.Insert(cur);
	}

	//------------------------------------------------------------------------------------------------
	// the routing rules (Job C): openings and clearance, counted per piece
	//------------------------------------------------------------------------------------------------
	//! The head clearance of a passage for the rules ('T' = tunnel corridor / tunnel room, else the route's stance)
	protected float ClearanceOf(string stance)
	{
		if (stance == "T")
			return m_Cfg.m_fHeadClearTunnel;

		if (stance == "C")
			return m_Cfg.m_fHeadClearC;

		if (stance == "P")
			return m_Cfg.m_fHeadClearP;

		return m_Cfg.m_fHeadClearS;
	}

	//------------------------------------------------------------------------------------------------
	//! True when the sagged span a..b passes through an opening it does not end in: within Opening radius of a
	//! socket's middle, at the socket's plane, below the head clearance. sockFloor: the floor at that socket.
	protected bool SpanCrossesOpening(vector a, vector b, vector sock, vector into, float sockFloor, float clearH, out vector crossPt)
	{
		vector d = b - a;
		float len = d.Length();
		if (len < 0.001)
			return false;

		float dip = m_Cfg.m_fSagDip * 4.0;
		int k = 2;
		while (k * 0.15 < len)
			k++;

		for (int i = 0; i <= k; i++)
		{
			float t = i * 1.0 / k;
			vector p = a + d * t;
			p[1] = p[1] - dip * t * (1.0 - t);
			float dx = p[0] - sock[0];
			float dz = p[2] - sock[2];
			if (Math.Sqrt(dx * dx + dz * dz) > m_Cfg.m_fOpeningRadius)
				continue;

			float plane = Math.AbsFloat((p[0] - sock[0]) * into[0] + (p[2] - sock[2]) * into[2]);
			if (plane > 0.7)
				continue;

			if (p[1] > sockFloor + clearH)
				continue;

			crossPt = p;
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The routing rules, counted per piece (the log lines the handoff asks for). Spans that cross an opening are
	//! rerouted over the arch first (a hook above the opening); what stays is counted.
	protected void CountRuleViolations(notnull array<ref array<vector>> runs, GZ_CaveWirePiece mine, string stance)
	{
		float clearH = ClearanceOf(stance);
		foreach (array<vector> run : runs)
		{
			int i = 0;
			int reroutes = 0;
			while (i < run.Count() - 1)
			{
				vector a = run[i];
				vector b = run[i + 1];

				// rule 1: never across an opening
				bool crossed = false;
				vector crossPt = vector.Zero;
				vector crossSock = vector.Zero;
				foreach (GZ_CaveWirePiece q : m_aPieces)
				{
					for (int si = 0; si < q.m_aSockWorld.Count(); si++)
					{
						vector s = q.m_aSockWorld[si];
						// the run may END at this socket's joint spots: that is not a crossing
						float dxa = s[0] - a[0];
						float dza = s[2] - a[2];
						float da = Math.Sqrt(dxa * dxa + dza * dza);
						float dxb = s[0] - b[0];
						float dzb = s[2] - b[2];
						float db = Math.Sqrt(dxb * dxb + dzb * dzb);
						if (da < 1.2 || db < 1.2)
							continue;

						float sockFloor = s[1];
						if (q.m_iKind >= 2)
							sockFloor = s[1] - 1.0;
						if (SpanCrossesOpening(a, b, s, q.m_aSockIntoWorld[si], sockFloor, clearH, crossPt))
						{
							crossed = true;
							crossSock = s;
							break;
						}
					}

					if (crossed)
						break;
				}

				if (crossed)
				{
					if (reroutes >= 20)
					{
						// safety net: never loop the reroute
						m_iCrossOpen++;
						i++;
						continue;
					}

					// reroute over the arch: a hook above the opening, as high as the ceiling allows
					vector hit;
					vector normal;
					float topY = crossSock[1] + 1.4;
					if (Trace(crossSock + Vector(0, 0.2, 0), crossSock + Vector(0, 8, 0), hit, normal))
						topY = hit[1] - m_Cfg.m_fHookOffset;

					vector over = Vector(crossSock[0], Math.Max(topY, crossSock[1] + 0.6), crossSock[2]);
					if (SpanClear(a, over) && SpanClear(over, b))
					{
						run.InsertAt(over, i + 1);
						m_iFixedCross++;
						reroutes++;
						i++;			// the new spans were just checked clear; on to the next span
						continue;
					}

					m_iCrossOpen++;
					Log(string.Format("   span crosses an opening at %1 and could not be rerouted", V(crossSock)));
					if (m_aBlocked.Count() < 6)
						m_aBlocked.Insert(string.Format("span across the opening at %1", V(crossSock)));
				}

				// rule 2: the lowest point of the span above the head clearance
				float lowY;
				vector lowP;
				LowestOfSpan(a, b, lowY, lowP);
				float floorY;
				if (clearH > 0.01 && FloorBelow(lowP, 8.0, floorY) && lowY - floorY < clearH)
				{
					// where the ceiling itself is lower than the clearance the line is tight in the corner: not a violation
					vector hit;
					vector normal;
					float ceilY = lowY + 3.0;
					if (Trace(lowP + Vector(0, 0.05, 0), lowP + Vector(0, 8, 0), hit, normal))
						ceilY = hit[1];

					if (ceilY - floorY < clearH + m_Cfg.m_fSagDip + 0.1)
					{
						// the passage is too low to keep the clearance: the line hugs the ceiling / wall corner
					}
					else
					{
						m_iBelowClear++;
						Log(string.Format("   span dips to %1 m over the floor at %2 (clearance %3)", (lowY - floorY).ToString(5, 2), V(lowP), clearH.ToString(4, 2)));
					}
				}

				i++;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	// wire entities
	//------------------------------------------------------------------------------------------------
	// sag
	//------------------------------------------------------------------------------------------------
	//! True when a span hanging `sag` m keeps free of rock and its lowest point keeps `keep` m over the floor
	protected bool HangOk(vector a, vector b, float sag, float keep)
	{
		if (!SpanClearDip(a, b, sag))
			return false;

		if (keep <= 0)
			return true;

		for (int i = 1; i < 6; i++)
		{
			float t = i / 6.0;
			vector p = a + (b - a) * t;
			p[1] = p[1] - sag * 4.0 * t * (1.0 - t);
			float floorY;
			if (FloorBelow(p, 6.0, floorY) && p[1] - floorY < keep)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The dip of one span: the wanted share of its length, halved until it fits; a short stretch of it even where nothing fits well
	protected float SagFor(vector a, vector b, float keep)
	{
		float dx = b[0] - a[0];
		float dz = b[2] - a[2];
		float flat = Math.Sqrt(dx * dx + dz * dz);
		float want = Math.Min(0.7, flat * m_Cfg.m_fSagRatio * Math.Min(1.3, flat / 2.0));
		if (want < 0.015)
			return 0;

		for (int tries = 0; tries < 4; tries++)
		{
			if (HangOk(a, b, want, keep))
				return want;

			want = want * 0.55;
		}

		// below the head clearance (a low passage): hang a little as long as the rock allows it
		if (SpanClearDip(a, b, want))
			return want;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! Hook points -> cable points: every span gets points on its hanging curve
	protected void SagPoints(notnull array<vector> hooks, float keep, notnull array<vector> pts)
	{
		pts.Insert(hooks[0]);
		for (int i = 0; i < hooks.Count() - 1; i++)
		{
			vector a = hooks[i];
			vector b = hooks[i + 1];
			float sag = SagFor(a, b, keep);
			if (sag > 0.015)
			{
				int n = Math.ClampInt(Math.Ceil(vector.Distance(a, b) / 0.3), 3, 16);
				for (int k = 1; k < n; k++)
				{
					float t = k * 1.0 / n;
					vector p = a + (b - a) * t;
					p[1] = p[1] - sag * 4.0 * t * (1.0 - t);
					pts.Insert(p);
				}
			}

			pts.Insert(b);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Leaves hooks out where the line is high above the floor, so it hangs in long spans. A hook stays where the route bends.
	protected void ThinHooks(notnull array<vector> hooks, float keep)
	{
		if (hooks.Count() < 3)
			return;

		float high = Math.Max(keep, m_Cfg.m_fSlackClear);
		int from = 0;
		while (from < hooks.Count() - 2)
		{
			vector a = hooks[from];
			vector c = hooks[from + 2];
			float len = vector.Distance(a, c);
			bool drop = len <= m_Cfg.m_fMaxSpan && SegDist(hooks[from + 1], a, c) < 0.7;
			if (drop)
				drop = HangOk(a, c, len * m_Cfg.m_fSagRatio, high);

			if (drop)
			{
				hooks.RemoveOrdered(from + 1);
				m_iThinned++;
			}
			else
			{
				from++;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	// merging
	//------------------------------------------------------------------------------------------------
	protected static float SegDist(vector p, vector a, vector b)
	{
		vector d = b - a;
		float len2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
		float t = 0;
		if (len2 > 0.000001)
			t = Math.Clamp(((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] + (p[2] - a[2]) * d[2]) / len2, 0, 1);

		return vector.Distance(p, a + d * t);
	}

	//------------------------------------------------------------------------------------------------
	protected bool NearLines(vector p, notnull array<ref array<vector>> lines)
	{
		foreach (array<vector> line : lines)
		{
			for (int i = 0; i < line.Count() - 1; i++)
			{
				if (SegDist(p, line[i], line[i + 1]) < m_Cfg.m_fMergeRadius)
					return true;
			}
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Where a branch joins: the hook of an accepted line nearest to `end` that can be reached from it; `fallback` when there is none
	protected vector JoinPoint(vector end, vector fallback, notnull array<ref array<vector>> lines)
	{
		vector best = fallback;
		float bestD = m_Cfg.m_fMergeRadius + m_Cfg.m_fSpacing;
		foreach (array<vector> line : lines)
		{
			foreach (vector q : line)
			{
				float dist = vector.Distance(end, q);
				if (dist < bestD && SpanClearDip(end, q, 0))
				{
					best = q;
					bestD = dist;
				}
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! The longest run is the trunk; of every further run only the stretches away from the lines already there are kept, each joined to them at a hook.
	protected void MergeRuns(notnull array<ref array<vector>> runs)
	{
		if (m_Cfg.m_fMergeRadius <= 0 || runs.Count() < 2)
			return;

		array<float> lens = {};
		foreach (array<vector> one : runs)
		{
			float total = 0;
			for (int i = 1; i < one.Count(); i++)
				total += vector.Distance(one[i - 1], one[i]);

			lens.Insert(total);
		}

		array<ref array<vector>> done = {};
		for (int pick = 0; pick < runs.Count(); pick++)
		{
			int longest = -1;
			for (int j = 0; j < runs.Count(); j++)
			{
				if (lens[j] >= 0 && (longest < 0 || lens[j] > lens[longest]))
					longest = j;
			}

			array<vector> run = runs[longest];
			lens[longest] = -1;
			if (done.Count() == 0)
			{
				done.Insert(run);
				continue;
			}

			array<bool> covered = {};
			foreach (vector pt : run)
				covered.Insert(NearLines(pt, done));

			int at = 0;
			while (at < run.Count())
			{
				if (covered[at])
				{
					m_iMerged++;
					at++;
					continue;
				}

				int to = at;
				while (to + 1 < run.Count() && !covered[to + 1])
					to++;

				array<vector> piece = {};
				if (at > 0)
				{
					vector head = JoinPoint(run[at], run[at - 1], done);
					piece.Insert(head);
				}

				for (int m = at; m <= to; m++)
					piece.Insert(run[m]);

				if (to + 1 < run.Count())
				{
					vector tail = JoinPoint(run[to], run[to + 1], done);
					piece.Insert(tail);
				}

				if (piece.Count() >= 2)
					done.Insert(piece);

				at = to + 1;
			}
		}

		runs.Clear();
		foreach (array<vector> kept : done)
			runs.Insert(kept);
	}

	//------------------------------------------------------------------------------------------------
	// hooks: ring + pin
	//------------------------------------------------------------------------------------------------
	//! Direction and distance from a hook point to the nearest rock within 1 m
	protected bool NearestRock(vector p, out vector dir, out float dist)
	{
		dist = 10.0;
		vector hit;
		vector normal;
		for (int x = -1; x <= 1; x++)
		{
			for (int y = -1; y <= 1; y++)
			{
				for (int z = -1; z <= 1; z++)
				{
					if (x == 0 && y == 0 && z == 0)
						continue;

					vector ray = Vector(x, y, z);
					ray.Normalize();
					if (!Trace(p, p + ray, hit, normal))
						continue;

					float far = vector.Distance(p, hit);
					if (far < dist)
					{
						dist = far;
						dir = ray;
					}

					// straight onto that face is shorter than the probe ray that found it
					float facing = normal[0] * ray[0] + normal[1] * ray[1] + normal[2] * ray[2];
					vector back = normal;
					if (facing > 0)
						back = normal * -1.0;

					vector into = back * -1.0;
					if (Trace(p, p + into, hit, normal) && vector.Distance(p, hit) < dist)
					{
						dist = vector.Distance(p, hit);
						dir = into;
					}
				}
			}
		}

		return dist < 9.0;
	}

	//------------------------------------------------------------------------------------------------
	protected void MakeHook(vector p, vector along, string name, int index, int layer)
	{
		float yaw = Math.Atan2(along[0], along[2]) * Math.RAD2DEG;
		IEntitySource ring = m_API.CreateEntity(RING, name + "h" + index.ToString(), layer, null, p, Vector(0, yaw, 0));
		if (ring)
		{
			m_API.SetEntityVisible(ring, m_Cfg.m_bVisible, false);
			m_iHooksMade++;
		}

		vector toRock;
		float dist;
		if (!NearestRock(p, toRock, dist))
		{
			m_iPinsShort++;
			return;
		}

		float need = dist + m_Cfg.m_fPinEmbed;
		ResourceName pin = PIN_65;
		if (need <= 0.11)
			pin = PIN_10;
		else if (need <= 0.19)
			pin = PIN_18;
		else if (need <= 0.31)
			pin = PIN_30;
		else if (need <= 0.46)
			pin = PIN_45;

		if (need > 0.68)
			m_iPinsShort++;

		// the pin model grows along its own up axis: turn that axis to the rock
		vector side = Vector(0, 1, 0);
		if (Math.AbsFloat(toRock[1]) > 0.9)
			side = Vector(0, 0, 1);

		float lean = side[0] * toRock[0] + side[1] * toRock[1] + side[2] * toRock[2];
		vector forward = side - toRock * lean;
		forward.Normalize();
		vector mat[4];
		Math3D.DirectionAndUpMatrix(forward, toRock, mat);
		vector axes[3];
		axes[0] = mat[0];
		axes[1] = mat[1];
		axes[2] = mat[2];
		vector ypr = Math3D.MatrixToAngles(axes);
		IEntitySource src = m_API.CreateEntity(pin, name + "p" + index.ToString(), layer, null, p, Vector(ypr[1], ypr[0], ypr[2]));
		if (!src)
			return;

		m_API.SetEntityVisible(src, m_Cfg.m_bVisible, false);
		m_iPins++;
		IEntity ent = m_API.SourceToEntity(src);
		if (!ent)
			return;

		vector world[4];
		ent.GetWorldTransform(world);
		vector up = world[1];
		up.Normalize();
		if (up[0] * toRock[0] + up[1] * toRock[1] + up[2] * toRock[2] < 0.95)
		{
			m_iPinsTurned++;
			if (m_iPinsTurned == 1)
				Log("WARNING: a pin points " + V(up) + " instead of " + V(toRock) + " (angle order)");
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void MakeHookMeshes(notnull array<vector> hooks, string name, int layer)
	{
		if (!m_Cfg.m_bHookMeshes)
			return;

		for (int i = 0; i < hooks.Count(); i++)
		{
			bool there = false;
			foreach (vector old : m_aHooked)
			{
				if (vector.Distance(old, hooks[i]) < 0.08)
				{
					there = true;
					break;
				}
			}

			if (there)
				continue;

			m_aHooked.Insert(hooks[i]);
			vector along = hooks[Math.MinInt(i + 1, hooks.Count() - 1)] - hooks[Math.MaxInt(i - 1, 0)];
			MakeHook(hooks[i], along, name, i, layer);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void MakeRun(notnull array<vector> hooks, string owner, int index, int layer, float keep)
	{
		string name = NAME_PREFIX + owner + "_" + index.ToString();
		array<vector> pts = {};
		SagPoints(hooks, keep, pts);
		bool done = false;
		if (m_Cfg.m_bOneEntity)
		{
			IEntitySource wire = MakeWireEntity(pts, 0, pts.Count() - 1, name, layer);
			if (wire)
			{
				int expected = pts.Count() - 1;
				int got = CableCount(wire);
				if (got == expected)
				{
					done = true;
					m_iWiresMade++;
					m_iSpansMade += expected;
				}
				else
				{
					Log(string.Format("WARNING %1: %2 cables read back, %3 expected: deleting it and making one entity per span", name, got, expected));
					m_API.BeginEntityAction("GZ cave wire: delete");
					m_API.DeleteEntity(wire);
					m_API.EndEntityAction();
				}
			}
		}

		if (done)
		{
			MakeHookMeshes(hooks, name, layer);
			return;
		}

		for (int i = 0; i < pts.Count() - 1; i++)
		{
			IEntitySource w = MakeWireEntity(pts, i, 1, name + "s" + i.ToString(), layer);
			if (w)
			{
				m_iWiresMade++;
				m_iSpansMade++;
			}
		}

		MakeHookMeshes(hooks, name, layer);
	}

	//------------------------------------------------------------------------------------------------
	//! GZ cable kit: one run through exactly these points (ring and pin at each, sag between them). Returns the cables made.
	int StringRun(notnull array<vector> hooks, string owner, int layer, float keep)
	{
		if (hooks.Count() < 2)
			return 0;

		m_iSpansMade = 0;
		MakeRun(hooks, owner, 0, layer, keep);
		return m_iSpansMade;
	}

	//------------------------------------------------------------------------------------------------
	//! Cable points of one span as StringRun would hang it. False: it dips under `keep` or meets rock.
	bool PreviewSpan(vector a, vector b, float keep, notnull array<vector> pts)
	{
		array<vector> two = {};
		two.Insert(a);
		two.Insert(b);
		SagPoints(two, keep, pts);
		return HangOk(a, b, SagFor(a, b, keep), keep);
	}

	//------------------------------------------------------------------------------------------------
	protected int CableCount(IEntitySource wire)
	{
		BaseContainerList cables = wire.GetObjectArray("Cables");
		if (!cables)
			return -1;

		return cables.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! One PowerlineEntity with `spans` cables between hooks[first] .. hooks[first + spans]. Same call order as SCR_PowerlineGeneratorEntity.CreatePowerLines (and GZ_CaveWireTest):
	//! create without material; in ONE edit sequence set Material, fetch the entity, convert every point to its local space, add the cables, end the sequence.
	protected IEntitySource MakeWireEntity(notnull array<vector> hooks, int first, int spans, string name, int layer)
	{
		m_API.BeginEntityAction("GZ cave wire");
		IEntitySource wire = m_API.CreateEntity(WIRE, name, layer, null, hooks[first], vector.Zero);
		if (!wire)
		{
			m_API.EndEntityAction();
			Log("CreateEntity returned null for " + WIRE);
			return null;
		}

		m_API.BeginEditSequence(wire);
		m_API.SetVariableValue(wire, null, "Material", WIRE_MATERIAL);
		IEntity wireEnt = m_API.SourceToEntity(wire);
		if (!wireEnt)
		{
			m_API.EndEditSequence(wire);
			m_API.EndEntityAction();
			Log("SourceToEntity null after Material for " + name);
			return wire;
		}

		array<vector> locals = {};
		for (int p = 0; p <= spans; p++)
			locals.Insert(wireEnt.CoordToLocal(hooks[first + p]));

		for (int i = 0; i < spans; i++)
		{
			m_API.CreateObjectArrayVariableMember(wire, null, "Cables", "Cable", i);
			array<ref ContainerIdPathEntry> path = { new ContainerIdPathEntry("Cables", i) };
			m_API.SetVariableValue(wire, path, "StartPoint", locals[i].ToString(false));
			m_API.SetVariableValue(wire, path, "EndPoint", locals[i + 1].ToString(false));
		}

		m_API.EndEditSequence(wire);
		m_API.EndEntityAction();
		if (wire.GetName() != name)
			m_API.RenameEntity(wire, name);

		m_API.SetEntityVisible(wire, m_Cfg.m_bVisible, false);
		return wire;
	}
}

//------------------------------------------------------------------------------------------------
//! The plugin: settings, the subscription to the cave kit's piece-built hook, and the by-hand entry points.
[WorkbenchPluginAttribute(name: "GZ Cave Wire", description: "Hangs powerline wires along the route of cave pieces (selection, or automatically when the cave kit places a piece)", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF0E7)]
class GZ_CaveWirePlugin : WorldEditorPlugin
{
	[Attribute("0", UIWidgets.CheckBox, "Build wires automatically when the cave kit of the GZ tool places a piece (GZ_CaveHook.s_OnPieceBuilt)", category: "Wires")]
	protected bool m_bAutoBuildOnPlace;

	[Attribute("1", UIWidgets.CheckBox, "Rooms: wire every outlet, also when no link piece is joined (off = only outlets with a link joined)", category: "Wires")]
	protected bool m_bRoomsAllOutlets;

	[Attribute("1", UIWidgets.CheckBox, "Wires visible in the editor (the eye icon of the entities). Applies to wires made from now on and to 'Apply visibility'", category: "Wires")]
	protected bool m_bShowWires;

	[Attribute("1.75", UIWidgets.EditBox, "Distance between hooks in m (1.5 to 2 looks right: the wire sags little, so more hooks instead of more sag)", category: "Wires")]
	protected float m_fHookSpacing;

	[Attribute("5", UIWidgets.EditBox, "Widest span in m across a place where no hook can be found (no ceiling, open shaft)", category: "Wires")]
	protected float m_fMaxGapSpan;

	[Attribute("0.12", UIWidgets.EditBox, "Hook distance from the ceiling surface in m", category: "Wires")]
	protected float m_fHookOffsetM;

	[Attribute("1", UIWidgets.CheckBox, "One powerline entity with many cables per wire run (checked after creation; falls back to one entity per span if the cable count is wrong). Off = one entity per span", category: "Wires")]
	protected bool m_bOneEntityPerRun;

	[Attribute("1", UIWidgets.CheckBox, "Sag-aware clearance: the span is sampled on the sagged curve and must keep the margin free of rock everywhere (catches clipping on complex forms). Off = the old straight centre ray", category: "Clearance")]
	protected bool m_bClearCheck;

	[Attribute("0.12", UIWidgets.EditBox, "Cable sag at mid-span in m the clearance test assumes", category: "Clearance")]
	protected float m_fSagDipM;

	[Attribute("0.06", UIWidgets.EditBox, "Free space in m to the rock every sample of the sagged span must keep", category: "Clearance")]
	protected float m_fClearMarginM;

	[Attribute("6", UIWidgets.EditBox, "Subdivision passes on blocked spans (halvings; 6 recommended with the sag-aware test)", category: "Clearance")]
	protected int m_iSubPasses;

	[Attribute("1", UIWidgets.CheckBox, "Wall hooks: where the ceiling refuses a hook (steep wall, overhang), hang the cable from the wall", category: "Clearance")]
	protected bool m_bWallHooks;

	[Attribute("1", UIWidgets.CheckBox, "Rusty anchor meshes (TT_Cave_Wire_Hook) at the hook points, so the cables visibly hang from something. Ceiling hooks only", category: "Wires")]
	protected bool m_bHookMeshes;

	[Attribute("1", UIWidgets.CheckBox, "Timbered tunnel pieces (<piece>_Sup*) and tunnel rooms (Room_*): hang wires on them too, traced at runtime from the tunnel catalog (no route file)", category: "Tunnels")]
	protected bool m_bTunnelsOn;

	[Attribute("0", UIWidgets.CheckBox, "Tunnels: swap the cable wall (right <-> left). Off = _Sup / _SupLamp on the right wall seen from the piece's origin, _SupL / _SupLampL on the left (ts_rollout's convention)", category: "Tunnels")]
	protected bool m_bTunnelsFlipSide;

	[Attribute("1.68", UIWidgets.EditBox, "Tunnels: height in m of the line's pin at a joint (the built-in cable's height, ts_lib CABLE_Z)", category: "Tunnels")]
	protected float m_fJointZ;

	[Attribute("0.725", UIWidgets.EditBox, "Tunnels: distance in m either side of the joint's middle where the line is pinned (ts_lib CABLE_X)", category: "Tunnels")]
	protected float m_fJointX;

	[Attribute("2.0", UIWidgets.EditBox, "Head clearance in m over the floor: the lowest point of a span, sag included, keeps this in a standing passage. A passage whose own ceiling is lower is exempt (the line is tight at the ceiling)", category: "Rules")]
	protected float m_fHeadClearS;

	[Attribute("0.9", UIWidgets.EditBox, "The same in a crouch passage (corner-tight: only the floor distance is kept)", category: "Rules")]
	protected float m_fHeadClearC;

	[Attribute("0.5", UIWidgets.EditBox, "The same in a prone passage", category: "Rules")]
	protected float m_fHeadClearP;

	[Attribute("1.5", UIWidgets.EditBox, "The same for tunnel corridors and tunnel rooms (their joint pins sit at the Joint height, which is below the standing clearance)", category: "Rules")]
	protected float m_fHeadClearTunnel;

	[Attribute("2.5", UIWidgets.EditBox, "Slack clearance in m over the floor: a span that stays above this may sag and stay long (slack is welcome where there is room)", category: "Rules")]
	protected float m_fSlackClear;

	[Attribute("0.75", UIWidgets.EditBox, "Opening radius in m: a sagged span that comes this close to the middle of an opening it does not end in, below the head clearance, crosses it", category: "Rules")]
	protected float m_fOpeningRadius;

	[Attribute("0.5", UIWidgets.EditBox, "Hook spacing in m where the line climbs from wall to ceiling (well supported, no sag on the climb)", category: "Rules")]
	protected float m_fClimbSpacing;

	[Attribute("0.09", UIWidgets.EditBox, "Sag at mid-span as a share of the span length (0.09 = 18 cm on a 2 m span). The dip is reduced where rock or the head clearance is in the way. 0 = straight spans", category: "Wires")]
	protected float m_fSagRatio;

	[Attribute("4.5", UIWidgets.EditBox, "Longest span in m where the line is high above the floor (Slack clearance): hooks in between are left out and the cable hangs", category: "Wires")]
	protected float m_fMaxSpan;

	[Attribute("1.0", UIWidgets.EditBox, "Merge radius in m: where two runs of a piece go side by side closer than this, only one line is strung and the other branches off it. 0 = off", category: "Wires")]
	protected float m_fMergeRadius;

	[Attribute("0.04", UIWidgets.EditBox, "How far in m the hook pins reach into the rock", category: "Wires")]
	protected float m_fPinEmbed;

	protected static bool s_bAttached;
	protected static GZ_CaveWirePlugin s_Instance;

	//------------------------------------------------------------------------------------------------
	void GZ_CaveWirePlugin()
	{
		s_Instance = this;
		Attach();
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_CaveWirePlugin()
	{
		if (s_Instance == this)
			s_Instance = null;

		if (s_bAttached && GZ_CaveHook.s_OnPieceBuilt)
		{
			GZ_CaveHook.s_OnPieceBuilt.Remove(OnPieceBuiltStatic);
			s_bAttached = false;
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static void OnPieceBuiltStatic(IEntitySource src, string pieceName, int kind)
	{
		if (s_Instance)
			s_Instance.OnPieceBuilt(src, pieceName, kind);
	}

	//------------------------------------------------------------------------------------------------
	//! THE HOOK: the one line that connects the wire generator to the cave kit
	protected void Attach()
	{
		if (s_bAttached)
			return;

		GZ_CaveHook.s_OnPieceBuilt.Insert(OnPieceBuiltStatic);
		s_bAttached = true;
		Print("GZ_CaveWire attached to GZ_CaveHook.s_OnPieceBuilt");
	}

	//------------------------------------------------------------------------------------------------
	protected void TakeSettings()
	{
		GZ_CaveWireCfg cfg = GZ_CaveWire.s_Cfg;
		cfg.m_fSpacing = Math.Clamp(m_fHookSpacing, 0.6, 6.0);
		cfg.m_fMaxGap = Math.Clamp(m_fMaxGapSpan, 0, 12.0);
		cfg.m_fHookOffset = Math.Clamp(m_fHookOffsetM, 0.02, 0.6);
		cfg.m_bOneEntity = m_bOneEntityPerRun;
		cfg.m_bVisible = m_bShowWires;
		cfg.m_bClearCheck = m_bClearCheck;
		cfg.m_fSagDip = Math.Clamp(m_fSagDipM, 0, 0.5);
		cfg.m_fClearMargin = Math.Clamp(m_fClearMarginM, 0.01, 0.3);
		cfg.m_iSubPasses = Math.ClampInt(m_iSubPasses, 1, 12);
		cfg.m_bWallHooks = m_bWallHooks;
		cfg.m_bHookMeshes = m_bHookMeshes;
		cfg.m_bAllOutlets = m_bRoomsAllOutlets;
		cfg.m_bTunnels = m_bTunnelsOn;
		cfg.m_bTunnelsFlipSide = m_bTunnelsFlipSide;
		cfg.m_fJointZ = Math.Clamp(m_fJointZ, 0.5, 3.0);
		cfg.m_fJointX = Math.Clamp(m_fJointX, 0.1, 1.5);
		cfg.m_fHeadClearS = Math.Clamp(m_fHeadClearS, 0, 4.0);
		cfg.m_fHeadClearC = Math.Clamp(m_fHeadClearC, 0, 2.0);
		cfg.m_fHeadClearP = Math.Clamp(m_fHeadClearP, 0, 1.5);
		cfg.m_fHeadClearTunnel = Math.Clamp(m_fHeadClearTunnel, 0, 2.5);
		cfg.m_fSlackClear = Math.Clamp(m_fSlackClear, 0, 6.0);
		cfg.m_fOpeningRadius = Math.Clamp(m_fOpeningRadius, 0.2, 2.0);
		cfg.m_fClimbSpacing = Math.Clamp(m_fClimbSpacing, 0.15, 2.0);
		cfg.m_fSagRatio = Math.Clamp(m_fSagRatio, 0, 0.25);
		cfg.m_fMaxSpan = Math.Clamp(m_fMaxSpan, 1.0, 10.0);
		cfg.m_fMergeRadius = Math.Clamp(m_fMergeRadius, 0, 3.0);
		cfg.m_fPinEmbed = Math.Clamp(m_fPinEmbed, 0, 0.15);
	}

	//------------------------------------------------------------------------------------------------
	protected WorldEditorAPI GetApi()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return null;

		return worldEditor.GetApi();
	}

	//------------------------------------------------------------------------------------------------
	//! Invoked by the cave kit after every piece it places: kind 0 room, 1 link, 2 plug
	protected void OnPieceBuilt(IEntitySource src, string pieceName, int kind)
	{
		if (!m_bAutoBuildOnPlace || !src)
			return;

		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		TakeSettings();
		GZ_CaveWire.Db(true);
		if (m_bTunnelsOn)
			GZ_CaveWire.TunDb(true);

		IEntity piece = api.SourceToEntity(src);
		if (!piece)
		{
			GZ_CaveWire.Log("piece entity is null for " + pieceName);
			return;
		}

		if (kind == 2)
		{
			// a plug may have taken the place of a link: orphans go, the rooms around are wired again
			GZ_CaveWire.RebuildAround(piece.GetOrigin(), api);
			return;
		}

		GZ_CaveWire.BuildForPiece(piece, api);
	}

	//------------------------------------------------------------------------------------------------
	//! Plugins > GZ Cave Wire: wires for the selected pieces
	override void Run()
	{
		RebuildSelection();
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(IEntity e, notnull array<IEntity> list)
	{
		if (IsCavePiece(e))
			list.Insert(e);

		IEntity child = e.GetChildren();
		while (child)
		{
			Collect(child, list);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	static bool IsCavePiece(IEntity e)
	{
		string name = GZ_CaveWire.ModelName(e);
		return name.Contains("Cave_Shell_") || name.Contains("Cave_Link_") || name.Contains("Adapter_Mouth_") || GZ_CaveWire.IsTunnelPiece(name);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Rebuild wires for selection")]
	protected void RebuildSelection()
	{
		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		TakeSettings();
		GZ_CaveWire.Db(true);
		array<IEntity> pieces = {};
		int count = api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetSelectedEntity(i);
			if (!src)
				continue;

			IEntity e = api.SourceToEntity(src);
			if (e)
			{
				int before = pieces.Count();
				Collect(e, pieces);
				string anc = "";
				BaseContainer ancestor = src.GetAncestor();
				if (ancestor)
					anc = ancestor.GetResourceName();

				GZ_CaveWire.Log(string.Format("selected %1: model '%2', prefab '%3', children %4, found %5", i, GZ_CaveWire.ModelName(e), anc, e.GetChildren() != null, pieces.Count() - before));
				// fallback: the selected entity's own prefab path says it is a cave piece although the prefab data did not (recognised by the source, as the kit does)
				if (pieces.Count() == before && (anc.Contains("Cave_Shell_") || anc.Contains("Cave_Link_") || anc.Contains("Adapter_Mouth_") || anc.Contains("Tunnels/Support/Pieces/") || anc.Contains("Tunnels/Rooms/")))
					pieces.Insert(e);
			}
		}

		GZ_CaveWire.Log(string.Format("rebuild for selection: %1 selected, %2 cave pieces", count, pieces.Count()));
		// links first (rooms depend on them); mouthpieces are wired like links (their route runs A -> B like a link's);
		// timbered tunnel corridors before the tunnel rooms (2026-12-21)
		foreach (IEntity l : pieces)
		{
			string lName = GZ_CaveWire.ModelName(l);
			if (lName.Contains("Cave_Link_") || lName.Contains("Adapter_Mouth_") || GZ_CaveWire.IsTunnelSup(lName))
				GZ_CaveWire.BuildForPiece(l, api);
		}

		foreach (IEntity r : pieces)
		{
			string rName = GZ_CaveWire.ModelName(r);
			if (rName.Contains("Cave_Shell_") || GZ_CaveWire.IsTunnelRoom(rName))
				GZ_CaveWire.BuildForPiece(r, api);
		}
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Delete wires of selection")]
	protected void DeleteSelection()
	{
		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		array<IEntity> pieces = {};
		int count = api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetSelectedEntity(i);
			if (!src)
				continue;

			IEntity e = api.SourceToEntity(src);
			if (e)
				Collect(e, pieces);
		}

		int n = 0;
		foreach (IEntity p : pieces)
			n += GZ_CaveWire.DeleteForPiece(p, api);

		GZ_CaveWire.Log("deleted " + n + " wire entities of the selection");
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Delete all cave wires")]
	protected void DeleteEverything()
	{
		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		int n = GZ_CaveWire.DeleteAll(api);
		GZ_CaveWire.Log("deleted all cave wires: " + n);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Apply visibility to all wires")]
	protected void ApplyVisibility()
	{
		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		TakeSettings();
		int n = GZ_CaveWire.SetVisibleAll(api, m_bShowWires);
		GZ_CaveWire.Log("visibility " + m_bShowWires + " applied to " + n + " wire entities");
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Reload route file")]
	protected void ReloadRoutes()
	{
		GZ_CaveWire.Db(true);
		Attach();
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Trace diagnostics for selection")]
	protected void DiagSelection()
	{
		WorldEditorAPI api = GetApi();
		if (!api)
			return;

		GZ_CaveWire wire = new GZ_CaveWire(api, GZ_CaveWire.s_Cfg);
		int count = api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetSelectedEntity(i);
			if (!src)
				continue;

			IEntity e = api.SourceToEntity(src);
			if (e)
				wire.TraceDiagnostics(e);
		}
	}
}
#endif
