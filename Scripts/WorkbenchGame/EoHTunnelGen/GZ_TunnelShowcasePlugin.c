#ifdef WORKBENCH
//! Showcase of our own tunnel kit (2026-12-22; gallery layout added the same day, the tree fitted 89 of 199 pieces): every piece of the TT tunnel catalog (Prefabs/Tunnels: corridors of all three sizes,
//! turns, slopes, ladders, transitions, doorways, entrances, support pieces and the rooms) placed once and joined into one tree, to fly
//! through and inspect. Joints use the catalog's sockets and GZ_TunnelGrower.Attach, so they are the joints the generator and the snap
//! tool make.
//!
//! The tree grows from one straight corridor. Every further piece goes onto the oldest open end it fits (same size, path to path or
//! doorframe to doorway) where its footprint does not cover a placed piece at the same height. Pieces of the crouch and prone sizes
//! find room once a transition has opened that size, so the layout is grown in passes until nothing more fits. Every end left open
//! gets the dead end (or blocked doorway) of its size. The cave rooms, links and mouths have their own plugin (GZ Cave Debug System)
//! and are left out unless asked for.
//!
//! Every entity is named GZTS_..., "Delete showcase" removes exactly those. The pieces go into the CURRENT layer.
class GZ_ShowcaseItem
{
	int m_iPiece;
	vector m_vPos;
	float m_fYaw;
}

//! A socket of a placed piece that nothing sits on yet
class GZ_ShowcaseOpen
{
	int m_iItem;
	int m_iSocket;
	vector m_vPos;
	vector m_vDir;
}

[WorkbenchPluginAttribute(name: "GZ Tunnel Showcase", description: "Places every piece of our tunnel kit once, joined into one layout, rooms included, for inspection", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF0E8)]
class GZ_TunnelShowcasePlugin : WorldEditorPlugin
{
	[Attribute("0", UIWidgets.EditBox, "Variation: another number gives another order, so other pieces meet")]
	protected int m_iVariation;

	[Attribute("-40", UIWidgets.EditBox, "Height of the first piece over the terrain in m (negative = underground, as in play)")]
	protected float m_fHeight;

	[Attribute("0 0 0", UIWidgets.Coords, "Where the first piece stands (x and z). 0 0 0 = under the editor camera")]
	protected vector m_vOrigin;

	[Attribute("0", UIWidgets.CheckBox, "Include the cave pieces (shells, links, mouths, plugs). They have their own plugin, GZ Cave Debug System")]
	protected bool m_bCaves;

	[Attribute("0", UIWidgets.CheckBox, "Rebuild the tunnel catalog first (after pieces were added or changed; takes a while)")]
	protected bool m_bRebuildCatalog;

	[Attribute("1", UIWidgets.CheckBox, "Close every open end with the dead end of its size (no daylight, no open holes)")]
	protected bool m_bCaps;

	[Attribute("0", UIWidgets.ComboBox, "Layout. Gallery: every piece on its own spot, each opening with a short straight of its size and a dead end (all pieces fit). Tree: all pieces joined into one network (fits only part of the kit: most pieces have two ends, the open ends get boxed in)", "", { ParamEnum("Gallery", "0"), ParamEnum("Tree", "1") })]
	protected int m_iLayout;

	[Attribute("160", UIWidgets.EditBox, "Gallery: length of a row in m before the next row starts")]
	protected float m_fRowLength;

	[Attribute("6", UIWidgets.EditBox, "Gallery: free space between two pieces in m")]
	protected float m_fGap;

	protected static const string PREFIX = "GZTS_";
	protected static const float MARGIN = 0.35;		// footprints are shrunk by this much: neighbours that only touch at a joint do not count
	protected static const int PASSES = 8;

	protected ref GZ_TunnelCatalog m_Catalog;
	protected ref array<ref GZ_ShowcaseItem> m_aItems = {};
	protected ref array<ref GZ_ShowcaseOpen> m_aOpen = {};
	protected float m_fYawSign = 1;

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		Workbench.ScriptDialog("GZ Tunnel Showcase", "Builds into the current layer. Pick a scratch layer first.", this);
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
	protected bool Compatible(GZ_TunnelSocketDef a, GZ_TunnelSocketDef b)
	{
		if (a.m_iSize != b.m_iSize)
			return false;

		if (a.m_iRole == GZ_TunnelRole.PATH && b.m_iRole == GZ_TunnelRole.PATH)
			return true;

		if (a.m_iRole == GZ_TunnelRole.DOOR && b.m_iRole == GZ_TunnelRole.ROOMSIDE)
			return true;

		return a.m_iRole == GZ_TunnelRole.ROOMSIDE && b.m_iRole == GZ_TunnelRole.DOOR;
	}

	//------------------------------------------------------------------------------------------------
	//! Do the footprints of two placed pieces overlap (turned rectangles, separating axes) at overlapping heights?
	protected bool Hit(GZ_TunnelPieceDef a, vector posA, float yawA, GZ_TunnelPieceDef b, vector posB, float yawB)
	{
		if (posA[1] + a.m_vMax[1] - MARGIN < posB[1] + b.m_vMin[1] || posB[1] + b.m_vMax[1] - MARGIN < posA[1] + a.m_vMin[1])
			return false;

		vector halfA = (a.m_vMax - a.m_vMin) * 0.5;
		vector halfB = (b.m_vMax - b.m_vMin) * 0.5;
		float ax = Math.Max(halfA[0] - MARGIN, 0.05);
		float az = Math.Max(halfA[2] - MARGIN, 0.05);
		float bx = Math.Max(halfB[0] - MARGIN, 0.05);
		float bz = Math.Max(halfB[2] - MARGIN, 0.05);
		vector cA = posA + GZ_TunnelGrower.Rot((a.m_vMin + a.m_vMax) * 0.5, yawA);
		vector cB = posB + GZ_TunnelGrower.Rot((b.m_vMin + b.m_vMax) * 0.5, yawB);
		vector d = cB - cA;
		d[1] = 0;
		vector uA = GZ_TunnelGrower.Rot("1 0 0", yawA);
		vector vA = GZ_TunnelGrower.Rot("0 0 1", yawA);
		vector uB = GZ_TunnelGrower.Rot("1 0 0", yawB);
		vector vB = GZ_TunnelGrower.Rot("0 0 1", yawB);
		array<vector> axes = {uA, vA, uB, vB};
		foreach (vector axis : axes)
		{
			float rA = ax * Math.AbsFloat(vector.Dot(uA, axis)) + az * Math.AbsFloat(vector.Dot(vA, axis));
			float rB = bx * Math.AbsFloat(vector.Dot(uB, axis)) + bz * Math.AbsFloat(vector.Dot(vB, axis));
			if (Math.AbsFloat(vector.Dot(d, axis)) > rA + rB)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Overlaps(int piece, vector pos, float yaw, int joined)
	{
		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[piece];
		foreach (int i, GZ_ShowcaseItem item : m_aItems)
		{
			if (i == joined)
				continue;

			if (Hit(def, pos, yaw, m_Catalog.m_aPieces[item.m_iPiece], item.m_vPos, item.m_fYaw))
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected int AddItem(int piece, vector pos, float yaw, int taken)
	{
		GZ_ShowcaseItem item = new GZ_ShowcaseItem();
		item.m_iPiece = piece;
		item.m_vPos = pos;
		item.m_fYaw = yaw;
		int index = m_aItems.Insert(item);
		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[piece];
		foreach (int s, GZ_TunnelSocketDef socket : def.m_aSockets)
		{
			if (s == taken)
				continue;

			GZ_ShowcaseOpen open = new GZ_ShowcaseOpen();
			open.m_iItem = index;
			open.m_iSocket = s;
			open.m_vPos = pos + GZ_TunnelGrower.Rot(socket.m_vPos, yaw);
			open.m_vDir = GZ_TunnelGrower.Rot(socket.m_vDir, yaw);
			m_aOpen.Insert(open);
		}

		return index;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_TunnelSocketDef SocketOf(GZ_ShowcaseOpen open)
	{
		return m_Catalog.m_aPieces[m_aItems[open.m_iItem].m_iPiece].m_aSockets[open.m_iSocket];
	}

	//------------------------------------------------------------------------------------------------
	//! Puts the piece on the oldest open end it fits. False: it fits nowhere (yet)
	protected bool Attach(int piece, bool checkOverlap)
	{
		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[piece];
		for (int f = 0; f < m_aOpen.Count(); f++)
		{
			GZ_ShowcaseOpen open = m_aOpen[f];
			GZ_TunnelSocketDef openSocket = SocketOf(open);
			int count = def.m_aSockets.Count();
			for (int k = 0; k < count; k++)
			{
				int s = (k + m_iVariation) % count;
				if (s < 0)
					s += count;

				GZ_TunnelSocketDef socket = def.m_aSockets[s];
				if (!Compatible(openSocket, socket))
					continue;

				vector pos;
				float yaw;
				GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, pos, yaw);
				if (checkOverlap && Overlaps(piece, pos, yaw, open.m_iItem))
					continue;

				m_aOpen.RemoveOrdered(f);
				AddItem(piece, pos, yaw, s);
				return true;
			}
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsCave(GZ_TunnelPieceDef def)
	{
		string path = GZ_TunnelCatalog.PathOf(def.m_sPrefab);
		return path.Contains("/caves/") || def.m_sName.IndexOf("Cave_") == 0 || def.m_sName.IndexOf("Adapter_Mouth_") == 0;
	}

	//------------------------------------------------------------------------------------------------
	//! The shortest plain straight (two path ends, no support / lamp variant) that takes this end, -1: none
	protected int FindStub(GZ_TunnelSocketDef open)
	{
		int best = -1;
		float bestLen = 1e9;
		foreach (int p, GZ_TunnelPieceDef def : m_Catalog.m_aPieces)
		{
			if (def.m_iKind != GZ_TunnelKind.STRAIGHT || def.m_aSockets.Count() != 2 || IsCave(def) || def.m_sName.Contains("Sup"))
				continue;

			GZ_TunnelSocketDef a = def.m_aSockets[0];
			GZ_TunnelSocketDef b = def.m_aSockets[1];
			if (a.m_iSize != b.m_iSize || a.m_iRole != GZ_TunnelRole.PATH || b.m_iRole != GZ_TunnelRole.PATH || !Compatible(open, a))
				continue;

			float len = vector.Distance(a.m_vPos, b.m_vPos);
			if (len < bestLen)
			{
				bestLen = len;
				best = p;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! A one-ended closer (dead end or blocked doorway) that takes this end, -1: none
	protected int FindCap(GZ_TunnelSocketDef open)
	{
		foreach (int p, GZ_TunnelPieceDef def : m_Catalog.m_aPieces)
		{
			if (def.m_aSockets.Count() != 1 || (def.m_iKind != GZ_TunnelKind.CAP && def.m_iKind != GZ_TunnelKind.DOORCAP) || IsCave(def))
				continue;

			if (Compatible(open, def.m_aSockets[0]))
				return p;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! Puts `piece` with its first fitting socket on the open end (no overlap test)
	protected bool PlaceOn(GZ_ShowcaseOpen open, int piece)
	{
		GZ_TunnelSocketDef openSocket = SocketOf(open);
		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[piece];
		foreach (int s, GZ_TunnelSocketDef socket : def.m_aSockets)
		{
			if (!Compatible(openSocket, socket))
				continue;

			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, pos, yaw);
			AddItem(piece, pos, yaw, s);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Gallery: every piece on its own spot in rows, each opening with a short straight of its size and a dead end after it
	protected string PlanGallery(vector origin, notnull array<int> pieces)
	{
		float cursorX = 0;
		float cursorZ = 0;
		float rowDepth = 0;
		int stubs = 0;
		int capped = 0;
		int open = 0;
		foreach (int piece : pieces)
		{
			int first = m_aItems.Count();
			m_aOpen.Clear();
			AddItem(piece, vector.Zero, 0, -1);
			while (!m_aOpen.IsEmpty())
			{
				GZ_ShowcaseOpen end = m_aOpen[0];
				m_aOpen.RemoveOrdered(0);
				GZ_TunnelSocketDef socket = SocketOf(end);
				if (end.m_iItem == first)
				{
					int stub = FindStub(socket);
					if (stub >= 0 && PlaceOn(end, stub))
					{
						stubs++;
						continue;
					}
				}

				int cap = -1;
				if (m_bCaps)
					cap = FindCap(socket);

				if (cap >= 0 && PlaceOn(end, cap))
					capped++;
				else
					open++;
			}

			// the cluster's footprint, then the cluster moved onto the next free spot of the row
			float x0 = 1e9;
			float z0 = 1e9;
			float x1 = -1e9;
			float z1 = -1e9;
			for (int i = first; i < m_aItems.Count(); i++)
			{
				GZ_ShowcaseItem item = m_aItems[i];
				GZ_TunnelPieceDef def = m_Catalog.m_aPieces[item.m_iPiece];
				for (int c = 0; c < 4; c++)
				{
					float cx = def.m_vMin[0];
					if (c == 1 || c == 2)
						cx = def.m_vMax[0];

					float cz = def.m_vMin[2];
					if (c >= 2)
						cz = def.m_vMax[2];

					vector corner = item.m_vPos + GZ_TunnelGrower.Rot(Vector(cx, 0, cz), item.m_fYaw);
					x0 = Math.Min(x0, corner[0]);
					x1 = Math.Max(x1, corner[0]);
					z0 = Math.Min(z0, corner[2]);
					z1 = Math.Max(z1, corner[2]);
				}
			}

			if (cursorX > 0 && cursorX + (x1 - x0) > m_fRowLength)
			{
				cursorX = 0;
				cursorZ += rowDepth + m_fGap;
				rowDepth = 0;
			}

			vector shift = Vector(origin[0] + cursorX - x0, origin[1], origin[2] + cursorZ - z0);
			for (int j = first; j < m_aItems.Count(); j++)
			{
				m_aItems[j].m_vPos = m_aItems[j].m_vPos + shift;
			}

			cursorX += (x1 - x0) + m_fGap;
			rowDepth = Math.Max(rowDepth, z1 - z0);
		}

		m_aOpen.Clear();
		return string.Format("gallery: %1 pieces, %2 joint straights, %3 end caps, ends left open %4 (no straight or dead end of that kind), area %5 x %6 m", pieces.Count(), stubs, capped, open, m_fRowLength, cursorZ + rowDepth);
	}

	//------------------------------------------------------------------------------------------------
	//! The layout, without touching the world. Returns the report
	protected string Plan(vector origin)
	{
		m_aItems.Clear();
		m_aOpen.Clear();
		array<int> pieces = {};
		array<int> caps = {};
		int start = -1;
		foreach (int p, GZ_TunnelPieceDef def : m_Catalog.m_aPieces)
		{
			if (def.m_iKind == GZ_TunnelKind.MASK || def.m_aSockets.IsEmpty() || (!m_bCaves && IsCave(def)))
				continue;

			if (def.m_iKind == GZ_TunnelKind.CAP || def.m_iKind == GZ_TunnelKind.DOORCAP)
				caps.Insert(p);

			pieces.Insert(p);
			if (start < 0 && def.m_iKind == GZ_TunnelKind.STRAIGHT && def.m_iSize == GZ_TunnelSize.S && def.m_aSockets.Count() == 2)
				start = p;
		}

		if (pieces.IsEmpty())
			return "the tunnel catalog has no pieces";

		if (m_iLayout == 0)
			return PlanGallery(origin, pieces);

		if (start < 0)
			start = pieces[0];

		// the order: a turn of the list by the variation, the start piece out of it; the caps go in like every other piece (each
		// once), the end caps come after
		int n = pieces.Count();
		array<int> todo = {};
		int shift = Math.AbsInt(m_iVariation * 7) % n;
		for (int i = 0; i < n; i++)
		{
			int q = pieces[(i + shift) % n];
			if (q != start)
				todo.Insert(q);
		}

		AddItem(start, origin, 0, -1);
		for (int pass = 0; pass < PASSES && !todo.IsEmpty(); pass++)
		{
			bool progress = false;
			for (int t = 0; t < todo.Count(); t++)
			{
				// one-socket pieces (dead ends, entrances) last in a pass: early on they would use up the open ends others need
				GZ_TunnelPieceDef next = m_Catalog.m_aPieces[todo[t]];
				if (next.m_aSockets.Count() < 2 && pass < 2)
					continue;

				if (Attach(todo[t], true))
				{
					todo.RemoveOrdered(t);
					t--;
					progress = true;
				}
			}

			if (!progress && pass >= 2)
				break;
		}

		string skipped = "";
		foreach (int left : todo)
		{
			skipped = skipped + " " + m_Catalog.m_aPieces[left].m_sName;
		}

		int capped = 0;
		int open = 0;
		if (m_bCaps)
		{
			while (!m_aOpen.IsEmpty())
			{
				GZ_ShowcaseOpen end = m_aOpen[0];
				GZ_TunnelSocketDef socket = SocketOf(end);
				bool done = false;
				foreach (int c : caps)
				{
					GZ_TunnelPieceDef capDef = m_Catalog.m_aPieces[c];
					if (capDef.m_aSockets.Count() != 1 || !Compatible(socket, capDef.m_aSockets[0]))
						continue;

					vector capPos;
					float capYaw;
					GZ_TunnelGrower.Attach(end.m_vPos, end.m_vDir, capDef.m_aSockets[0], capPos, capYaw);
					m_aOpen.RemoveOrdered(0);
					AddItem(c, capPos, capYaw, 0);
					capped++;
					done = true;
					break;
				}

				if (!done)
				{
					m_aOpen.RemoveOrdered(0);
					open++;
				}
			}
		}
		else
		{
			open = m_aOpen.Count();
		}

		string report = string.Format("pieces %1 of %2, end caps %3, ends left open %4", n - todo.Count(), n, capped, open);
		if (skipped != "")
			report = report + ", pieces that fit nowhere:" + skipped;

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
	protected int DeleteShowcase(WorldEditorAPI api)
	{
		array<IEntitySource> found = {};
		Collect(api, found);
		if (found.IsEmpty())
			return 0;

		api.BeginEntityAction("Tunnel showcase: delete");
		foreach (IEntitySource gone : found)
		{
			api.DeleteEntity(gone);
		}

		api.EndEntityAction();
		return found.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! Which way the editor turns an entity for a yaw: a piece placed at 90 degrees, looked at, taken away again (own undo step)
	protected void YawProbe(WorldEditorAPI api, ResourceName prefab, vector at)
	{
		api.BeginEntityAction("Tunnel showcase: check rotation");
		IEntitySource src = api.CreateEntity(prefab, "", api.GetCurrentEntityLayerId(), null, at, Vector(0, 90, 0));
		if (src)
		{
			IEntity entity = api.SourceToEntity(src);
			if (entity)
			{
				vector mat[4];
				entity.GetWorldTransform(mat);
				if (vector.Dot(mat[2], GZ_TunnelGrower.Rot("0 0 1", 90)) < 0)
					m_fYawSign = -1;
			}

			api.DeleteEntity(src);
		}

		api.EndEntityAction();
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Build showcase")]
	protected void Build()
	{
		WorldEditorAPI api = Api();
		if (!api)
			return;

		m_Catalog = new GZ_TunnelCatalog(GZ_TunnelCatalog.KIT_TT);
		if (!m_Catalog.Get(api, m_bRebuildCatalog))
		{
			Print("GZ Tunnel Showcase: no tunnel catalog (" + m_Catalog.m_sFile + ")", LogLevel.WARNING);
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
		int removed = DeleteShowcase(api);
		string report = Plan(origin);
		if (m_aItems.IsEmpty())
		{
			Print("GZ Tunnel Showcase: " + report, LogLevel.WARNING);
			return;
		}

		m_fYawSign = 1;
		YawProbe(api, m_Catalog.m_aPieces[m_aItems[0].m_iPiece].m_sPrefab, origin);
		int made = 0;
		api.BeginEntityAction("Tunnel showcase: build");
		foreach (int i, GZ_ShowcaseItem item : m_aItems)
		{
			GZ_TunnelPieceDef def = m_Catalog.m_aPieces[item.m_iPiece];
			string name = PREFIX + i.ToString() + "_" + def.m_sName;
			if (api.CreateEntity(def.m_sPrefab, name, api.GetCurrentEntityLayerId(), null, item.m_vPos, Vector(0, item.m_fYaw * m_fYawSign, 0)))
				made++;
			else
				Print("GZ Tunnel Showcase: could not create " + def.m_sPrefab, LogLevel.WARNING);
		}

		api.EndEntityAction();
		Print(string.Format("GZ Tunnel Showcase (variation %1, %2 old entities removed, yaw sign %3): %4 entities at %5: %6", m_iVariation, removed, m_fYawSign, made, origin.ToString(false), report));
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Delete showcase")]
	protected void RemoveShowcase()
	{
		WorldEditorAPI api = Api();
		if (api)
			Print(string.Format("GZ Tunnel Showcase: %1 entities deleted", DeleteShowcase(api)));
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Close")]
	protected bool CloseDialog()
	{
		return false;
	}
}
#endif
