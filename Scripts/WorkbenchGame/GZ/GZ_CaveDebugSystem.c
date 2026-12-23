#ifdef WORKBENCH
//! Debug layout of the modular cave kit (2026-12-21): one connected cave that holds every room, link, mouthpiece and plug the catalog has a
//! prefab for, to look at and walk through. It uses the catalog and the placement maths of the cave kit (GZ_CaveCatalog), so the joints are the
//! ones a hand-placed cave gets.
//!
//! Rooms form a tree: every further room hangs on a free outlet by a link (the links take turns, joined by end A or B, the room turned to
//! whichever outlet and quarter turn fits). The free outlets that are left get the mouthpieces, then plugs, and every mouthpiece's tunnel ring
//! gets the tunnel kit's dead end of its size, so nothing is open to the daylight. Not every combination exists in one
//! layout: change "Variation" and build again for other pairings.
//!
//! Every entity is named GZDBG_..., "Delete debug caves" removes exactly those (and their wires). The pieces go into the CURRENT layer.
class GZ_CaveDebugItem
{
	int m_iPiece;
	vector m_vPos;
	float m_fYaw;
}

//! A room outlet that nothing sits on yet
class GZ_CaveDebugOutlet
{
	int m_iItem;
	vector m_vPos;
	vector m_vHeading;
}

[WorkbenchPluginAttribute(name: "GZ Cave Debug System", description: "Builds one connected cave with every room, link, mouthpiece and plug, for testing", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF188)]
class GZ_CaveDebugSystemPlugin : WorldEditorPlugin
{
	[Attribute("0", UIWidgets.EditBox, "Variation: another number gives other pairings of links, rooms, outlets and plugs")]
	protected int m_iVariation;

	[Attribute("-40", UIWidgets.EditBox, "Height of the first room over the terrain in m (negative = underground, as in play)")]
	protected float m_fHeight;

	[Attribute("0 0 0", UIWidgets.Coords, "Where the first room stands (x and z). 0 0 0 = under the editor camera")]
	protected vector m_vOrigin;

	[Attribute("0", UIWidgets.CheckBox, "Hang the powerline wires too (with the settings GZ Cave Wire used last). Takes a few minutes and Workbench does not respond meanwhile")]
	protected bool m_bAutoWires;

	protected static const string PREFIX = "GZDBG_";
	protected static const float OVERLAP_M2 = 2.0;
	protected static const float MAX_RESIDUAL = 25;

	protected ref GZ_CaveCatalog m_Catalog;
	protected ref array<ref GZ_CaveDebugItem> m_aItems = {};
	protected ref array<ref GZ_CaveDebugOutlet> m_aFree = {};

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		Workbench.ScriptDialog("GZ Cave Debug System", "Builds into the current layer. Pick a scratch layer first.", this);
	}

	//------------------------------------------------------------------------------------------------
	protected WorldEditorAPI Api()
	{
		WorldEditor editor = Workbench.GetModule(WorldEditor);
		if (!editor)
			return null;

		return editor.GetApi();
	}

	//------------------------------------------------------------------------------------------------
	//! The footprint of a piece in plan, false for a plug
	protected bool Quad(GZ_CavePiece def, vector pos, float yaw, notnull array<vector> quad)
	{
		if (def.m_iKind == GZ_CavePiece.KIND_ROOM)
		{
			GZ_CavePlace.RectCorners(def.m_fX0, def.m_fZ0, def.m_fX1, def.m_fZ1, pos, yaw, 0, quad);
			return true;
		}

		if (def.m_iKind == GZ_CavePiece.KIND_LINK && def.m_aSocks.Count() >= 2)
		{
			float zA = def.m_aSocks[0].m_vPos[2];
			float zB = def.m_aSocks[1].m_vPos[2];
			GZ_CavePlace.RectCorners(def.m_fX0, Math.Min(zA, zB), def.m_fX1, Math.Max(zA, zB), pos, yaw, 0, quad);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Does the piece cover ground another piece of the layout already covers (at about the same height)? `joined` is left out
	protected bool Overlaps(GZ_CavePiece def, vector pos, float yaw, int joined)
	{
		array<vector> mine = {};
		if (!Quad(def, pos, yaw, mine))
			return false;

		array<vector> theirs = {};
		foreach (int i, GZ_CaveDebugItem item : m_aItems)
		{
			if (i == joined || Math.AbsFloat(item.m_vPos[1] - pos[1]) > 16)
				continue;

			if (!Quad(m_Catalog.m_aPieces[item.m_iPiece], item.m_vPos, item.m_fYaw, theirs))
				continue;

			if (GZ_CavePlace.OverlapArea(mine, theirs, 0.6) > OVERLAP_M2)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected int AddItem(int piece, vector pos, float yaw)
	{
		GZ_CaveDebugItem item = new GZ_CaveDebugItem();
		item.m_iPiece = piece;
		item.m_vPos = pos;
		item.m_fYaw = yaw;
		return m_aItems.Insert(item);
	}

	//------------------------------------------------------------------------------------------------
	protected void AddOutlets(int itemIndex, int except)
	{
		GZ_CaveDebugItem item = m_aItems[itemIndex];
		GZ_CavePiece def = m_Catalog.m_aPieces[item.m_iPiece];
		foreach (int o, GZ_CaveOutlet outlet : def.m_aOutlets)
		{
			if (o == except)
				continue;

			GZ_CaveDebugOutlet free = new GZ_CaveDebugOutlet();
			free.m_iItem = itemIndex;
			free.m_vPos = item.m_vPos + GZ_CavePlace.Rot(outlet.m_vFloor, item.m_fYaw);
			free.m_vHeading = GZ_CavePlace.Rot(outlet.m_vOut, item.m_fYaw);
			m_aFree.Insert(free);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Hangs `room` on some free outlet by some link. False: it fits nowhere
	protected bool Attach(int room, notnull array<int> links, int turn)
	{
		GZ_CavePiece roomDef = m_Catalog.m_aPieces[room];
		int outlets = roomDef.m_aOutlets.Count();
		if (outlets == 0)
			return false;

		// the oldest free outlets first: the cave spreads out instead of running off in one line
		for (int f = 0; f < m_aFree.Count(); f++)
		{
			GZ_CaveDebugOutlet from = m_aFree[f];
			for (int l = 0; l < links.Count(); l++)
			{
				int link = links[(turn + l) % links.Count()];
				GZ_CavePiece linkDef = m_Catalog.m_aPieces[link];
				if (linkDef.m_aSocks.Count() != 2)
					continue;

				for (int e = 0; e < 2; e++)
				{
					int near = (turn + m_iVariation + e) % 2;
					GZ_CaveSock nearSock = linkDef.m_aSocks[near];
					GZ_CaveSock farSock = linkDef.m_aSocks[1 - near];
					vector linkPos;
					float linkYaw;
					GZ_CavePlace.AttachSocket(from.m_vPos, from.m_vHeading, nearSock.m_vPos, nearSock.m_vInto, linkPos, linkYaw);
					if (Overlaps(linkDef, linkPos, linkYaw, from.m_iItem))
						continue;

					vector farPos = linkPos + GZ_CavePlace.Rot(farSock.m_vPos, linkYaw);
					vector farHeading = GZ_CavePlace.Rot(farSock.m_vInto, linkYaw);
					for (int k = 0; k < outlets * 4; k++)
					{
						int outlet = (turn + m_iVariation + k / 4) % outlets;
						int step = (m_iVariation + k) % 4;
						vector roomPos;
						float roomYaw;
						float residual;
						GZ_CavePlace.AttachRoom(farPos, farHeading, roomDef.m_aOutlets[outlet], step, false, roomPos, roomYaw, residual);
						if (Math.AbsFloat(residual) > MAX_RESIDUAL || Overlaps(roomDef, roomPos, roomYaw, -1))
							continue;

						AddItem(link, linkPos, linkYaw);
						int added = AddItem(room, roomPos, roomYaw);
						m_aFree.RemoveOrdered(f);
						AddOutlets(added, outlet);
						return true;
					}
				}
			}
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The layout, without touching the world. Returns the report lines
	protected string Plan(vector origin)
	{
		array<int> rooms = {};
		array<int> links = {};
		array<int> mouths = {};
		array<int> plugs = {};
		foreach (int p, GZ_CavePiece def : m_Catalog.m_aPieces)
		{
			if (!def.m_bHasPrefab)
				continue;

			if (def.m_iKind == GZ_CavePiece.KIND_ROOM)
				rooms.Insert(p);
			else if (def.m_iKind == GZ_CavePiece.KIND_LINK)
				links.Insert(p);
			else if (def.m_iKind == GZ_CavePiece.KIND_MOUTH)
				mouths.Insert(p);
			else
				plugs.Insert(p);
		}

		m_aItems.Clear();
		m_aFree.Clear();
		if (rooms.IsEmpty() || links.IsEmpty())
			return "the catalog has no rooms or no links with a prefab";

		int seed = Math.AbsInt(m_iVariation);
		AddItem(rooms[seed % rooms.Count()], origin, 0);
		AddOutlets(0, -1);
		int linked = 0;
		string skipped = "";
		for (int r = 1; r < rooms.Count(); r++)
		{
			int room = rooms[(seed + r) % rooms.Count()];
			if (Attach(room, links, seed + linked))
				linked++;
			else
				skipped = skipped + " " + m_Catalog.m_aPieces[room].ShortName();
		}

		int mouthsPlaced = 0;
		int crowded = 0;
		foreach (int m, int mouth : mouths)
		{
			if (m_aFree.IsEmpty())
				break;

			GZ_CavePiece mouthDef = m_Catalog.m_aPieces[mouth];
			if (mouthDef.m_aSocks.IsEmpty())
				continue;

			GZ_CaveSock roomEnd = mouthDef.m_aSocks[0];
			foreach (GZ_CaveSock sock : mouthDef.m_aSocks)
			{
				if (sock.m_sId == "A")
					roomEnd = sock;
			}

			GZ_CaveDebugOutlet at = m_aFree[(seed + m * 3) % m_aFree.Count()];
			vector mouthPos;
			float mouthYaw;
			GZ_CavePlace.AttachSocket(at.m_vPos, at.m_vHeading, roomEnd.m_vPos, roomEnd.m_vInto, mouthPos, mouthYaw);
			AddItem(mouth, mouthPos, mouthYaw);
			m_aFree.RemoveItem(at);
			mouthsPlaced++;
		}

		int plugsPlaced = 0;
		if (!plugs.IsEmpty())
		{
			foreach (GZ_CaveDebugOutlet open : m_aFree)
			{
				int plug = plugs[(seed + plugsPlaced) % plugs.Count()];
				GZ_CavePiece plugDef = m_Catalog.m_aPieces[plug];
				if (plugDef.m_aSocks.IsEmpty())
				{
					crowded++;
					continue;
				}

				vector plugPos;
				float plugYaw;
				GZ_CavePlace.AttachSocket(open.m_vPos, open.m_vHeading, plugDef.m_aSocks[0].m_vPos, plugDef.m_aSocks[0].m_vInto, plugPos, plugYaw);
				AddItem(plug, plugPos, plugYaw);
				plugsPlaced++;
			}
		}

		string report = string.Format("rooms %1 of %2, links placed %3 (%4 kinds), mouths %5 of %6, plugs %7 (%8 kinds)", linked + 1, rooms.Count(), linked, links.Count(), mouthsPlaced, mouths.Count(), plugsPlaced, plugs.Count());
		if (skipped != "")
			report = report + ", rooms that fit nowhere:" + skipped;

		if (crowded > 0)
			report = report + ", outlets left open (plug without a socket): " + crowded.ToString();

		return report;
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(WorldEditorAPI api, notnull array<IEntitySource> found)
	{
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (src && src.GetName().IndexOf(PREFIX) == 0)
				found.Insert(src);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected int DeleteDebug(WorldEditorAPI api)
	{
		array<IEntitySource> found = {};
		Collect(api, found);
		if (found.IsEmpty())
			return 0;

		foreach (IEntitySource piece : found)
		{
			IEntity entity = api.SourceToEntity(piece);
			if (entity)
				GZ_CaveWire.DeleteForPiece(entity, api);
		}

		api.BeginEntityAction("Cave debug: delete");
		foreach (IEntitySource gone : found)
			api.DeleteEntity(gone);

		api.EndEntityAction();
		return found.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! The tunnel kit's dead end on every mouthpiece's ring (the tunnel catalog knows both sockets). Returns how many
	protected int CapMouths(WorldEditorAPI api, float sign)
	{
		GZ_TunnelCatalog tunnels = new GZ_TunnelCatalog(GZ_TunnelCatalog.KIT_TT);
		if (!tunnels.Load())
		{
			Print("GZ Cave Debug: no tunnel catalog, the mouth rings stay open", LogLevel.WARNING);
			return 0;
		}

		int capped = 0;
		foreach (int i, GZ_CaveDebugItem item : m_aItems)
		{
			GZ_CavePiece def = m_Catalog.m_aPieces[item.m_iPiece];
			if (def.m_iKind != GZ_CavePiece.KIND_MOUTH)
				continue;

			// the tunnel catalog names a piece by its prefab file
			string file = FilePath.StripExtension(FilePath.StripPath(def.m_sPrefab));
			string endName = "End";
			if (def.m_sClasses == "C")
				endName = "C_End";
			else if (def.m_sClasses == "P")
				endName = "P_End";

			GZ_TunnelPieceDef mouth = tunnels.Find(file);
			GZ_TunnelPieceDef end = tunnels.Find(endName);
			if (!mouth || !end || end.m_aSockets.IsEmpty())
			{
				Print("GZ Cave Debug: " + file + " or " + endName + " is not in the tunnel catalog, ring left open", LogLevel.WARNING);
				continue;
			}

			// the ring socket is the one that looks away from the room (+z); the dead end's socket looks -z, so both stand at the same yaw
			GZ_TunnelSocketDef ring;
			foreach (GZ_TunnelSocketDef socket : mouth.m_aSockets)
			{
				if (socket.m_vDir[2] > 0.5)
					ring = socket;
			}

			if (!ring)
			{
				Print("GZ Cave Debug: no ring socket on " + file, LogLevel.WARNING);
				continue;
			}

			vector at = item.m_vPos + GZ_CavePlace.Rot(ring.m_vPos, item.m_fYaw) - GZ_CavePlace.Rot(end.m_aSockets[0].m_vPos, item.m_fYaw);
			string name = PREFIX + "cap_" + i.ToString() + "_" + endName;
			if (api.CreateEntity(end.m_sPrefab, name, api.GetCurrentEntityLayerId(), null, at, Vector(0, item.m_fYaw * sign, 0)))
				capped++;
		}

		return capped;
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Build debug caves")]
	protected void Build()
	{
		WorldEditorAPI api = Api();
		if (!api)
			return;

		m_Catalog = new GZ_CaveCatalog();
		if (!m_Catalog.Load())
		{
			Print("GZ Cave Debug: no catalog at " + GZ_CaveCatalog.FILE, LogLevel.WARNING);
			return;
		}

		vector origin = m_vOrigin;
		if (origin[0] == 0 && origin[2] == 0)
		{
			vector camera[4];
			BaseWorld world = api.GetWorld();
			world.GetCamera(world.GetCurrentCameraId(), camera);
			origin = camera[3];
		}

		origin[1] = api.GetTerrainSurfaceY(origin[0], origin[2]) + m_fHeight;
		int removed = DeleteDebug(api);
		string report = Plan(origin);

		float sign = 1;
		bool signKnown = false;
		array<IEntitySource> made = {};
		api.BeginEntityAction("Cave debug: build");
		foreach (int i, GZ_CaveDebugItem item : m_aItems)
		{
			GZ_CavePiece def = m_Catalog.m_aPieces[item.m_iPiece];
			string name = PREFIX + i.ToString() + "_" + def.m_sName;
			IEntitySource src = api.CreateEntity(def.m_sPrefab, name, api.GetCurrentEntityLayerId(), null, item.m_vPos, Vector(0, item.m_fYaw * sign, 0));
			made.Insert(src);
			if (!src)
			{
				Print("GZ Cave Debug: could not create " + def.m_sPrefab, LogLevel.WARNING);
				continue;
			}

			// the first piece that is visibly turned tells which way the editor counts the yaw
			float turned = Math.AbsFloat(GZ_CavePlace.Wrap(item.m_fYaw));
			if (signKnown || turned < 5 || turned > 175)
				continue;

			IEntity entity = api.SourceToEntity(src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			signKnown = true;
			if (Math.AbsFloat(GZ_CavePlace.Wrap(GZ_CavePlace.YawOf(mat[2]) - item.m_fYaw)) > 2)
			{
				sign = -1;
				api.SetVariableValue(src, null, "angleY", (-item.m_fYaw).ToString());
			}
		}

		int capped = CapMouths(api, sign);
		api.EndEntityAction();
		report = report + string.Format(", mouth rings capped %1", capped);

		if (m_bAutoWires)
		{
			// links first, rooms after: the rooms take their line from the links that stand on their outlets. Each piece is wired once:
			// the cave kit's hook would rebuild the two rooms beside every link again, and a room takes seconds
			int wiredCount = 0;
			for (int pass = 0; pass < 2; pass++)
			{
				foreach (int w, GZ_CaveDebugItem wired : m_aItems)
				{
					GZ_CavePiece wiredDef = m_Catalog.m_aPieces[wired.m_iPiece];
					bool isRoom = wiredDef.m_iKind == GZ_CavePiece.KIND_ROOM;
					if (w >= made.Count() || !made[w] || wiredDef.m_iKind == GZ_CavePiece.KIND_PLUG || isRoom != (pass == 1))
						continue;

					IEntity standing = api.SourceToEntity(made[w]);
					if (!standing)
						continue;

					wiredCount++;
					Print(string.Format("GZ Cave Debug: wiring %1 (%2)", wiredDef.m_sName, wiredCount));
					GZ_CaveWire wire = new GZ_CaveWire(api, GZ_CaveWire.s_Cfg);
					wire.BuildPiece(standing, false);
				}
			}
		}

		Print(string.Format("GZ Cave Debug (variation %1, %2 old entities removed): %3 pieces at %4: %5", m_iVariation, removed, m_aItems.Count(), origin.ToString(false), report));
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Delete debug caves")]
	protected void RemoveDebugCaves()
	{
		WorldEditorAPI api = Api();
		if (api)
			Print(string.Format("GZ Cave Debug: %1 entities deleted", DeleteDebug(api)));
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Close")]
	protected bool CloseDialog()
	{
		return false;
	}
}
#endif
