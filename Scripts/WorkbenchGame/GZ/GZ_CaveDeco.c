//! Automatic cave decoration: scatters the TT_Deco set over cave shells and links, no manual placement.
//!
//! When: after every piece the cave kit / snap tool places (GZ_CaveHook.s_OnPieceBuilt, switch "Decorate pieces when they are placed"),
//! or by the plugin buttons (Plugins > GZ Cave Decorate) for the selection or for all cave pieces in the world.
//! How: rays against the piece find floor and ceiling; openings from the cave catalog stay free; solid pieces on the floor only near walls,
//! so the middle stays walkable; the same piece at the same place gets the same decoration (seeded by its position).
//! Entities are named GZD_<piece>_<n>; re-decorating a piece deletes its old ones first, deleting a piece
//! takes them along (GZ_CaveDecoOwner). Mouthpieces and plugs are never decorated.

class GZ_CaveDecoHit
{
	vector m_vFloor;
	vector m_vCeil;
	float m_fWall;	//!< distance to the nearest wall in m
}

[WorkbenchPluginAttribute(name: "GZ Cave Decorate", description: "Scatters stalactites, stalagmites, columns and more over cave pieces (selection, all, or automatically when a piece is placed)", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF6E3)]
class GZ_CaveDecoPlugin : WorldEditorPlugin
{
	static const string PREFIX = "GZD_";		// the same in GZ_CaveDecoOwner

	[Attribute("1", UIWidgets.CheckBox, "Decorate pieces when they are placed", category: "Decoration")]
	protected bool m_bDecorateOnPlace;

	[Attribute("1", UIWidgets.CheckBox, "Also decorate link passages (hanging pieces only, so the way stays free)", category: "Decoration")]
	protected bool m_bDecorateLinks;

	[Attribute("1", UIWidgets.ComboBox, "How much decoration", "", { ParamEnum("Sparse", "0"), ParamEnum("Normal", "1"), ParamEnum("Dense", "2"), ParamEnum("Very dense", "3") }, category: "Decoration")]
	protected int m_iPreset;

	[Attribute("1.0", UIWidgets.EditBox, "Extra factor on the preset's density (1 = the preset as it is; Normal = about one group per 9 m2 of floor)", category: "Decoration")]
	protected float m_fDensity;

	[Attribute("2.2", UIWidgets.EditBox, "Free radius in m around every opening of a piece", category: "Decoration")]
	protected float m_fOpeningFree;

	[Attribute("2.0", UIWidgets.EditBox, "Hanging pieces over the middle keep this free height in m above the floor", category: "Decoration")]
	protected float m_fHeadClear;

	[Attribute("1.4", UIWidgets.EditBox, "Solid pieces stand only this close to a wall in m", category: "Decoration")]
	protected float m_fWallBand;

	[Attribute("0", UIWidgets.EditBox, "Seed: change it for another arrangement", category: "Decoration")]
	protected int m_iSeed;

	protected static bool s_bAttached;

	protected WorldEditorAPI m_Api;
	protected BaseWorld m_World;
	protected ref array<ref GZ_CaveDecoAsset> m_aAssets = {};
	protected ref RandomGenerator m_Rand = new RandomGenerator();
	protected ref array<IEntity> m_aParts = {};
	protected ref array<vector> m_aOpenings = {};	//!< world space
	protected ref array<vector> m_aTaken = {};		//!< floor pieces placed in this run: x, radius, z
	protected ref array<vector> m_aHung = {};		//!< the same for ceiling pieces
	protected string m_sOwner;
	protected static const ref array<string> SIZES = { "S", "M", "L", "XL", "XXL" };
	protected int m_iMade;

	protected static GZ_CaveDecoPlugin s_Instance;

	//------------------------------------------------------------------------------------------------
	void GZ_CaveDecoPlugin()
	{
		s_Instance = this;
		if (s_bAttached)
			return;

		GZ_CaveHook.s_OnPieceBuilt.Insert(OnPieceBuiltStatic);
		s_bAttached = true;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_CaveDecoPlugin()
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
	protected bool Init()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return false;

		m_Api = worldEditor.GetApi();
		if (!m_Api)
			return false;

		m_World = m_Api.GetWorld();
		if (m_aAssets.IsEmpty())
			GZ_CaveDecoAssets.Fill(m_aAssets);

		return m_World != null;
	}

	//------------------------------------------------------------------------------------------------
	protected void OnPieceBuilt(IEntitySource src, string pieceName, int kind)
	{
		if (!m_bDecorateOnPlace || !src || kind == 2 || !Init())
			return;

		IEntity piece = m_Api.SourceToEntity(src);
		if (!piece)
			return;

		m_Api.BeginEntityAction("GZ cave decoration");
		Decorate(piece);
		m_Api.EndEntityAction();
	}

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		Workbench.ScriptDialog("GZ Cave Decorate", "Settings apply to pieces placed from now on and to the buttons.", this);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Close", true)]
	protected void Close()
	{
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Decorate selected pieces")]
	protected void DecorateSelected()
	{
		if (!Init())
			return;

		array<IEntity> pieces = {};
		int count = m_Api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			IEntity e = m_Api.SourceToEntity(m_Api.GetSelectedEntity(i));
			if (e)
				Collect(e, pieces);
		}

		DecorateAll(pieces);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Decorate all cave pieces")]
	protected void DecorateWorld()
	{
		if (!Init())
			return;

		array<IEntity> pieces = {};
		int count = m_Api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_Api.GetEditorEntity(i);
			if (!src)
				continue;

			IEntity e = m_Api.SourceToEntity(src);
			if (e)
				Collect(e, pieces);
		}

		DecorateAll(pieces);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Remove all decorations")]
	protected void RemoveAll()
	{
		if (!Init())
			return;

		m_Api.BeginEntityAction("GZ cave decoration: remove");
		int n = Delete(PREFIX);
		m_Api.EndEntityAction();
		PrintFormat("GZ_CaveDeco: %1 decorations removed", n);
	}

	//------------------------------------------------------------------------------------------------
	//! Decorations whose cave piece no longer stands where it was decorated: deleted before 2026-12-29, or moved since
	[ButtonAttribute("Remove leftover decorations")]
	protected void RemoveLeftovers()
	{
		if (!Init())
			return;

		array<IEntity> pieces = {};
		array<IEntitySource> decorations = {};
		int count = m_Api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_Api.GetEditorEntity(i);
			if (!src)
				continue;

			if (src.GetName().IndexOf(PREFIX) == 0)
			{
				decorations.Insert(src);
				continue;
			}

			IEntity e = m_Api.SourceToEntity(src);
			if (e)
				Collect(e, pieces, true);
		}

		set<string> owners = new set<string>();
		foreach (IEntity piece : pieces)
			owners.Insert(GZ_CaveDecoOwner.Of(piece));

		array<IEntitySource> kill = {};
		foreach (IEntitySource d : decorations)
		{
			string name = d.GetName();
			string owner = name.Substring(PREFIX.Length(), name.LastIndexOf("_") - PREFIX.Length());
			if (!owners.Contains(owner))
				kill.Insert(d);
		}

		m_Api.BeginEntityAction("GZ cave decoration: remove leftovers");
		foreach (IEntitySource k : kill)
			m_Api.DeleteEntity(k);

		m_Api.EndEntityAction();
		PrintFormat("GZ_CaveDeco: %1 of %2 decorations had no cave piece any more and are removed (%3 cave pieces stand)", kill.Count(), decorations.Count(), pieces.Count());
	}

	//------------------------------------------------------------------------------------------------
	protected void DecorateAll(notnull array<IEntity> pieces)
	{
		int total;
		m_Api.BeginEntityAction("GZ cave decoration");
		foreach (IEntity piece : pieces)
		{
			Decorate(piece);
			total += m_iMade;
		}

		m_Api.EndEntityAction();
		PrintFormat("GZ_CaveDeco: %1 decorations on %2 pieces", total, pieces.Count());
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(IEntity e, notnull array<IEntity> pieces, bool links = false)
	{
		string name = GZ_CaveWire.ModelName(e);
		if (name.Contains("Cave_Shell_") || ((links || m_bDecorateLinks) && name.Contains("Cave_Link_")))
		{
			// an entity is reached on its own and again as a child of its parent prefab
			if (pieces.Find(e) == -1)
				pieces.Insert(e);
		}

		IEntity child = e.GetChildren();
		while (child)
		{
			Collect(child, pieces, links);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected int Delete(string prefix)
	{
		array<IEntitySource> kill = {};
		int count = m_Api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_Api.GetEditorEntity(i);
			if (src && src.GetName().IndexOf(prefix) == 0)
				kill.Insert(src);
		}

		foreach (IEntitySource k : kill)
			m_Api.DeleteEntity(k);

		return kill.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! Openings of this piece from the catalog (ROOM: OUTLET lines, LINK: SOCK lines), turned into world space
	protected void ReadOpenings(IEntity piece, string model)
	{
		m_aOpenings.Clear();
		FileHandle file = FileIO.OpenFile("$profile:GZ_CaveCatalog.txt", FileMode.READ);
		if (!file)
		{
			Print("GZ_CaveDeco: no cave catalog, openings are not kept free", LogLevel.WARNING);
			return;
		}

		vector mat[4];
		piece.GetWorldTransform(mat);
		bool inside;
		bool done;
		string line;
		while (file.ReadLine(line) >= 0)
		{
			array<string> f = {};
			line.Split(";", f, false);
			if (f.Count() < 3)
				continue;

			if (f[0] == "ROOM" || f[0] == "LINK" || f[0] == "MOUTH" || f[0] == "PLUG")
			{
				// the catalog can list a piece twice: the first block is enough
				done = done || (inside && !m_aOpenings.IsEmpty());
				inside = !done && f[2].Contains("/" + model + ".et");
				continue;
			}

			if (inside && (f[0] == "OUTLET" || f[0] == "SOCK") && f.Count() >= 5)
			{
				// Blender (x right, y forward, z up) to piece-local (x, z, y)
				vector inPiece = Vector(f[2].ToFloat(), f[4].ToFloat(), f[3].ToFloat());
				m_aOpenings.Insert(inPiece.Multiply4(mat));
			}
		}

		file.Close();
	}

	//------------------------------------------------------------------------------------------------
	protected void AddParts(IEntity e)
	{
		m_aParts.Insert(e);
		IEntity child = e.GetChildren();
		while (child)
		{
			AddParts(child);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool Trace(vector from, vector to, out vector hit, out vector normal)
	{
		TraceParam trace = new TraceParam();
		trace.Start = from;
		trace.End = to;
		trace.Flags = TraceFlags.ENTS;
		trace.IncludeArray = m_aParts;
		float f = m_World.TraceMove(trace, null);
		if (f >= 1)
			return false;

		hit = from + (to - from) * f;
		normal = trace.TraceNorm;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! How often the line from -> to passes a surface of the piece. Both ways, because a trace may or may not report the back of a surface
	protected int Crossings(vector from, vector to)
	{
		array<float> at = {};
		vector dir = to - from;
		float length = dir.Length();
		dir = dir * (1 / length);
		vector hit, n;
		for (int way = 0; way < 2; way++)
		{
			float gone = 0;
			for (int i = 0; i < 24 && gone < length; i++)
			{
				bool found;
				if (way == 0)
					found = Trace(from + dir * gone, to, hit, n);
				else
					found = Trace(to - dir * gone, from, hit, n);

				if (!found)
					break;

				float d = vector.Distance(from, hit);
				bool known = false;
				foreach (float o : at)
					known = known || Math.AbsFloat(o - d) < 0.02;

				if (!known)
					at.Insert(d);

				if (way == 0)
					gone = d + 0.01;
				else
					gone = length - d + 0.01;
			}
		}

		return at.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! Is this point in the rock and not in the air of the cave? The rooms are thick shells: in the rock too there is a surface below and
	//! one above, but the way out of the rock passes an odd number of surfaces. Three directions vote, so that a small gap does not decide
	protected bool InRock(vector p)
	{
		int votes = Crossings(p, p + Vector(0, 80, 0)) % 2;
		votes += Crossings(p, p + Vector(26, 75, 8)) % 2;
		votes += Crossings(p, p + Vector(-15, 75, 25)) % 2;
		return votes >= 2;
	}

	//------------------------------------------------------------------------------------------------
	//! A point inside the piece has floor below, ceiling above and walls around it
	protected GZ_CaveDecoHit Probe(vector p)
	{
		vector floorHit, ceilHit, hit, n;
		if (!Trace(p, p - Vector(0, 30, 0), floorHit, n) || n[1] < 0.7)
			return null;

		if (!Trace(p, p + Vector(0, 30, 0), ceilHit, n) || n[1] > -0.4)
			return null;

		if (ceilHit[1] - floorHit[1] < 1.0)
			return null;

		int walls;
		float nearest = 1000;
		vector mid = floorHit + Vector(0, Math.Min(1.0, 0.5 * (ceilHit[1] - floorHit[1])), 0);
		for (int i = 0; i < 8; i++)
		{
			float a = i * (Math.PI * 2) / 8;
			if (!Trace(mid, mid + Vector(Math.Cos(a), 0, Math.Sin(a)) * 25, hit, n))
				continue;

			walls++;
			nearest = Math.Min(nearest, vector.Distance(mid, hit));
		}

		if (walls < 5 || InRock(mid))
			return null;

		GZ_CaveDecoHit result = new GZ_CaveDecoHit();
		result.m_vFloor = floorHit;
		result.m_vCeil = ceilHit;
		result.m_fWall = nearest;
		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! The surface round the footprint: all of it there and not too uneven. `sink` = how far the piece goes into the rock so that
	//! no edge of its foot hangs in the air (dir 1 = ceiling, -1 = floor)
	protected bool Seated(vector surface, float radius, float dir, out float sink)
	{
		sink = 0;
		float r = Math.Max(0.15, radius * 0.9);
		float allowed = 0.25 + 0.5 * radius;
		vector hit, n;
		for (int i = 0; i < 8; i++)
		{
			float a = i * (Math.PI * 2) / 8;
			vector start = surface + Vector(Math.Cos(a) * r, -dir * (allowed + 0.4), Math.Sin(a) * r);
			if (!Trace(start, start + Vector(0, dir * 2 * (allowed + 0.4), 0), hit, n))
				return false;

			float off = dir * (hit[1] - surface[1]);
			if (Math.AbsFloat(off) > allowed)
				return false;

			sink = Math.Max(sink, off);
		}

		// the foot goes well into the rock, the larger the deeper: on a slope nothing may show a flat underside
		sink += Math.Min(0.35, 0.03 + 0.1 * radius);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Free(vector p, float radius, notnull array<vector> taken)
	{
		foreach (vector o : m_aOpenings)
		{
			if (vector.DistanceXZ(p, o) < m_fOpeningFree + radius && Math.AbsFloat(p[1] - o[1]) < 5)
				return false;
		}

		foreach (vector t : taken)
		{
			float dx = p[0] - t[0];
			float dz = p[2] - t[2];
			float min = 0.8 * (radius + t[1]);
			if (dx * dx + dz * dz < min * min)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_CaveDecoAsset Find(string kind, int size)
	{
		// several shapes share a kind and size: take any of them
		array<GZ_CaveDecoAsset> shapes = {};
		foreach (GZ_CaveDecoAsset a : m_aAssets)
		{
			if (a.m_sKind == kind && a.m_sSize == SIZES[size])
				shapes.Insert(a);
		}

		if (shapes.IsEmpty())
			return null;

		return shapes[m_Rand.RandInt(0, shapes.Count())];
	}

	//------------------------------------------------------------------------------------------------
	//! Largest size of a kind that is not taller than `limit` m; -1 = none
	protected int Largest(string kind, float limit)
	{
		int best = -1;
		foreach (GZ_CaveDecoAsset a : m_aAssets)
		{
			if (a.m_sKind == kind && a.m_fHeight <= limit)
				best = Math.Max(best, SIZES.Find(a.m_sSize));
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! Big rooms get big pieces: mostly the largest that fits or the one below, now and then a smaller one
	protected int SizeFor(int largest, bool hero)
	{
		if (hero)
			return largest;

		float roll = m_Rand.RandFloat01();
		int down = 0;
		if (roll > 0.85)
			down = 3;
		else if (roll > 0.65)
			down = 2;
		else if (roll > 0.35)
			down = 1;

		return Math.Max(0, largest - down);
	}

	//------------------------------------------------------------------------------------------------
	protected bool Spawn(notnull GZ_CaveDecoAsset asset, vector pos, float scale, float yaw = -1000, float tilt = 0)
	{
		if (yaw < -999)
			yaw = m_Rand.RandFloatXY(0, 360);

		string name = PREFIX + m_sOwner + "_" + m_iMade.ToString();
		IEntitySource src = m_Api.CreateEntity(asset.m_sPrefab, name, m_Api.GetCurrentEntityLayerId(), null, pos, Vector(m_Rand.RandFloatXY(-tilt, tilt), yaw, m_Rand.RandFloatXY(-tilt, tilt)));
		if (!src)
			return false;

		m_Api.SetVariableValue(src, null, "scale", scale.ToString());
		m_iMade++;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! One hanging piece at this spot, if it fits
	protected bool Hang(GZ_CaveDecoHit spot, string kind)
	{
		float room = spot.m_vCeil[1] - spot.m_vFloor[1];
		int largest = Largest(kind, 0.55 * room);
		if (largest < 0)
			return false;

		GZ_CaveDecoAsset a = Find(kind, SizeFor(largest, false));
		if (!a)
			return false;

		float scale = m_Rand.RandFloatXY(0.55, 1.45);
		float tip = room - a.m_fHeight * scale;
		// over the middle the head stays free; along the walls a lower tip is fine
		if (tip < 0.2 || (tip < m_fHeadClear && spot.m_fWall > 0.9))
			return false;

		float radius = a.m_fRadius * scale;
		float sink;
		if (!Free(spot.m_vCeil, radius, m_aHung) || !Seated(spot.m_vCeil, radius, 1, sink))
			return false;

		if (!Spawn(a, spot.m_vCeil + Vector(0, sink, 0), scale, -1000, 4))
			return false;

		m_aHung.Insert(Vector(spot.m_vCeil[0], radius, spot.m_vCeil[2]));
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! A stalactite and the stalagmite its drips build, tips on one vertical line. Both or none.
	//! Over the middle of the floor only small pairs, along the walls up to the largest that the height takes.
	protected bool Pair(GZ_CaveDecoHit spot, bool hero)
	{
		float room = spot.m_vCeil[1] - spot.m_vFloor[1];
		int largest = Largest("Stalactite", 0.55 * room);
		if (largest < 0)
			return false;

		int size = SizeFor(largest, hero);
		bool middle = spot.m_fWall > m_fWallBand;
		if (middle)
		{
			// high rooms may hang big ones over the middle too, their tips stay far overhead
			int most = 1;
			if (room > 6)
				most = 2;
			if (room > 9)
				most = 3;

			size = Math.Min(size, most);
		}

		GZ_CaveDecoAsset top = Find("Stalactite", size);
		GZ_CaveDecoAsset bottom = Find("Stalagmite", size);
		if (!top || !bottom)
			return false;

		float scale = m_Rand.RandFloatXY(0.6, 1.4);
		// the showpieces grow to what the room takes, past the largest model if need be
		if (hero)
			scale = Math.Clamp(m_Rand.RandFloatXY(0.3, 0.48) * room / top.m_fHeight, 0.9, 1.8);
		// the stalagmite is a little smaller or larger than its partner, never a copy
		float below = scale * m_Rand.RandFloatXY(0.65, 1.15);
		if (middle)
		{
			// over the walking space mostly small ones, now and then a knee-high one
			below = Math.Min(below, 0.9);
			int knee = 0;
			if (m_Rand.RandFloat01() > 0.75)
				knee = 1;

			bottom = Find("Stalagmite", knee);
			if (!bottom)
				return false;
		}

		float gap = room - top.m_fHeight * scale - bottom.m_fHeight * below;
		if (gap < 0.3 || (middle && room - top.m_fHeight * scale < m_fHeadClear))
			return false;

		float rTop = top.m_fRadius * scale;
		float rBottom = bottom.m_fRadius * below;
		float sinkTop, sinkBottom;
		if (!Free(spot.m_vCeil, rTop, m_aHung) || !Free(spot.m_vFloor, rBottom, m_aTaken))
			return false;

		if (!Seated(spot.m_vCeil, rTop, 1, sinkTop) || !Seated(spot.m_vFloor, rBottom, -1, sinkBottom))
			return false;

		if (!Spawn(top, spot.m_vCeil + Vector(0, sinkTop, 0), scale))
			return false;

		m_aHung.Insert(Vector(spot.m_vCeil[0], rTop, spot.m_vCeil[2]));
		if (Spawn(bottom, spot.m_vFloor - Vector(0, sinkBottom, 0), below, -1000, 3))
		{
			m_aTaken.Insert(Vector(spot.m_vFloor[0], rBottom, spot.m_vFloor[2]));
			Litter(spot.m_vFloor, rBottom);
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! One floor piece at this spot, if it fits
	protected bool Stand(GZ_CaveDecoHit spot, string kind)
	{
		float room = spot.m_vCeil[1] - spot.m_vFloor[1];
		int largest = Largest(kind, 0.4 * room);
		if (largest < 0)
			largest = 0;

		// flat pieces (terraces) would fit under any ceiling by height: the room's height caps their width too
		largest = Math.Min(largest, Math.ClampInt((room - 1.5) / 1.6, 0, 4));

		GZ_CaveDecoAsset a = Find(kind, SizeFor(largest, false));
		if (!a)
			return false;

		float scale = m_Rand.RandFloatXY(0.55, 1.45);
		float radius = a.m_fRadius * scale;
		// solid pieces leave the middle free: the bigger ones may reach further from the wall, but never more than their own width
		if (a.m_bSolid && (spot.m_fWall > m_fWallBand + 0.5 * radius || spot.m_fWall < 0.5 * radius))
			return false;

		float sink;
		if (a.m_fHeight * scale > room - 0.2)
			return false;

		if (!Free(spot.m_vFloor, radius, m_aTaken) || !Seated(spot.m_vFloor, radius, -1, sink))
			return false;

		// terraces need level ground: they neither float nor drown
		if (kind == "Gour" && sink > 0.25)
			return false;

		float tilt = 0;
		if (kind != "Gour")
			tilt = 6;

		if (!Spawn(a, spot.m_vFloor - Vector(0, sink, 0), scale, -1000, tilt))
			return false;

		m_aTaken.Insert(Vector(spot.m_vFloor[0], radius, spot.m_vFloor[2]));
		if (kind == "Boulders")
			Litter(spot.m_vFloor, radius);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Flowstone running down the nearest usable wall: front (+Z) into the room, foot on the floor, pushed back to the
	//! deepest recess behind it so that no edge stands off the rock
	protected bool Flow(GZ_CaveDecoHit spot)
	{
		float room = spot.m_vCeil[1] - spot.m_vFloor[1];
		int largest = Largest("Flowstone", 0.85 * room);
		if (largest < 0)
			return false;

		GZ_CaveDecoAsset a = Find("Flowstone", SizeFor(largest, false));
		if (!a)
			return false;

		float scale = m_Rand.RandFloatXY(0.8, 1.2);
		float height = a.m_fHeight * scale;
		if (height > room - 0.2)
			return false;

		float radius = a.m_fRadius * scale;
		vector eye = spot.m_vFloor + Vector(0, Math.Min(1.0, 0.5 * room), 0);
		float turn = m_Rand.RandFloatXY(0, Math.PI * 2);
		vector hit, n;
		if (!Trace(eye, eye + Vector(Math.Cos(turn), 0, Math.Sin(turn)) * 12, hit, n) || Math.AbsFloat(n[1]) > 0.45)
			return false;

		float len = Math.Sqrt(n[0] * n[0] + n[2] * n[2]);
		vector front = Vector(n[0] / len, 0, n[2] / len);
		if (vector.Dot(front, eye - hit) < 0)
			front = front * -1;

		vector side = Vector(front[2], 0, -front[0]);
		vector foot = Vector(hit[0], spot.m_vFloor[1], hit[2]);
		float back = 1000;
		float reach = -1000;
		for (int i = -1; i <= 1; i++)
		{
			for (int k = 0; k < 2; k++)
			{
				float up = 0.3 + k * Math.Max(0, 0.65 * height - 0.3);
				vector from = foot + side * (i * 0.55 * radius) + front * 1.2 + Vector(0, up, 0);
				vector wall, wn;
				if (!Trace(from, from - front * 2.6, wall, wn))
					return false;

				float off = vector.Dot(wall - foot, front);
				back = Math.Min(back, off);
				reach = Math.Max(reach, off);
			}
		}

		if (reach - back > 0.35 + 0.1 * height)
			return false;

		vector pos = foot + front * back;
		vector ground, gn;
		vector above = pos + front * (reach - back + 0.25) + Vector(0, 0.8, 0);
		if (!Trace(above, above - Vector(0, 2, 0), ground, gn))
			return false;

		pos[1] = ground[1] - 0.05;
		if (!Free(pos, radius * 0.7, m_aTaken))
			return false;

		if (!Spawn(a, pos, scale, Math.Atan2(front[0], front[2]) * Math.RAD2DEG))
			return false;

		m_aTaken.Insert(Vector(pos[0], radius * 0.7, pos[2]));
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Small stuff crowding the foot of a bigger piece: rubble, drip nubs, candles, in very different sizes and overlapping
	protected void Litter(vector centre, float radius)
	{
		int count = m_Rand.RandInt(0, 6);
		for (int i = 0; i < count; i++)
		{
			float roll = m_Rand.RandFloat01();
			string kind = "Boulders";
			if (roll > 0.8)
				kind = "Candles";
			else if (roll > 0.45)
				kind = "Stalagmite";

			GZ_CaveDecoAsset a = Find(kind, 0);
			if (!a)
				continue;

			float a0 = m_Rand.RandFloatXY(0, Math.PI * 2);
			float d = radius * 0.6 + m_Rand.RandFloatXY(0.1, 1.3);
			vector from = centre + Vector(Math.Cos(a0) * d, 0.7, Math.Sin(a0) * d);
			vector hit, n;
			if (!Trace(from, from - Vector(0, 1.5, 0), hit, n) || n[1] < 0.7 || InRock(from))
				continue;

			float scale = m_Rand.RandFloatXY(0.2, 0.65);
			bool blocked = false;
			foreach (vector o : m_aOpenings)
				blocked = blocked || (vector.DistanceXZ(hit, o) < m_fOpeningFree && Math.AbsFloat(hit[1] - o[1]) < 5);

			if (!blocked)
				Spawn(a, hit - Vector(0, 0.04, 0), scale, -1000, 10);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A column scaled to the height of the room at this spot
	protected bool Column(GZ_CaveDecoHit spot)
	{
		if (spot.m_fWall > m_fWallBand + 0.6)
			return false;

		float room = spot.m_vCeil[1] - spot.m_vFloor[1];
		array<GZ_CaveDecoAsset> fitting = {};
		foreach (GZ_CaveDecoAsset a : m_aAssets)
		{
			if (a.m_sKind != "Column")
				continue;

			float fit = room / a.m_fHeight;
			if (fit >= 0.75 && fit <= 1.6)
				fitting.Insert(a);
		}

		if (!fitting.IsEmpty())
		{
			GZ_CaveDecoAsset pick = fitting[m_Rand.RandInt(0, fitting.Count())];
			float scale = room / pick.m_fHeight;
			float radius = pick.m_fRadius * scale;
			float sink, sinkTop;
			if (!Free(spot.m_vFloor, radius, m_aTaken) || !Seated(spot.m_vFloor, radius * 0.7, -1, sink) || !Seated(spot.m_vCeil, radius * 0.45, 1, sinkTop))
				return false;

			// stretched by what both ends are dug in
			scale = (room + sink + sinkTop) / pick.m_fHeight;
			if (!Spawn(pick, spot.m_vFloor - Vector(0, sink, 0), scale))
				return false;

			m_aTaken.Insert(Vector(spot.m_vFloor[0], radius, spot.m_vFloor[2]));
			m_aHung.Insert(Vector(spot.m_vFloor[0], radius, spot.m_vFloor[2]));
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void Decorate(notnull IEntity piece)
	{
		m_iMade = 0;
		string model = GZ_CaveWire.ModelName(piece);
		bool link = model.Contains("Cave_Link_");
		if (!model.Contains("Cave_Shell_") && !(link && m_bDecorateLinks))
			return;

		vector origin = piece.GetOrigin();
		int ix = Math.Round(origin[0] * 10);
		int iy = Math.Round(origin[1] * 10);
		int iz = Math.Round(origin[2] * 10);
		m_sOwner = GZ_CaveDecoOwner.Of(piece);
		Delete(PREFIX + m_sOwner + "_");

		m_Rand.SetSeed(ix * 73856093 + iz * 19349663 + iy + m_iSeed * 83492791);
		ReadOpenings(piece, model);
		m_aParts.Clear();
		AddParts(piece);
		m_aTaken.Clear();
		m_aHung.Clear();

		vector mins, maxs;
		piece.GetWorldBounds(mins, maxs);
		float area = (maxs[0] - mins[0]) * (maxs[2] - mins[2]);
		// about half of a bounding box is cave floor
		float preset = 1;
		if (m_iPreset == 0)
			preset = 0.5;
		else if (m_iPreset == 2)
			preset = 1.9;
		else if (m_iPreset == 3)
			preset = 3.2;

		int groups = Math.Round(0.5 * area / 9 * preset * Math.Clamp(m_fDensity, 0, 4));
		int placed;
		// the big ones first, while there is still room for them
		int heroes;
		if (!link)
			heroes = Math.ClampInt(Math.Round(area / 60 * Math.Min(preset, 1.9)), 2, 24);

		for (int h = 0; h < heroes * 40 && heroes > 0; h++)
		{
			vector q = Vector(m_Rand.RandFloatXY(mins[0], maxs[0]), m_Rand.RandFloatXY(mins[1], maxs[1]), m_Rand.RandFloatXY(mins[2], maxs[2]));
			GZ_CaveDecoHit tall = Probe(q);
			if (!tall || tall.m_vCeil[1] - tall.m_vFloor[1] < 3.5 || tall.m_fWall > m_fWallBand + 2)
				continue;

			bool big;
			if (m_Rand.RandFloat01() < 0.45)
				big = Column(tall);
			else
				big = Pair(tall, true);

			if (big)
				heroes--;
		}

		// drip water follows cracks: most things gather round a few places, the rest of the floor stays nearly bare
		array<vector> wet = {};
		int spots = Math.ClampInt(groups / 6, 2, 14);
		for (int w = 0; w < spots; w++)
			wet.Insert(Vector(m_Rand.RandFloatXY(mins[0], maxs[0]), 0, m_Rand.RandFloatXY(mins[2], maxs[2])));

		for (int i = 0; i < groups * 40 && placed < groups; i++)
		{
			vector p = Vector(m_Rand.RandFloatXY(mins[0], maxs[0]), m_Rand.RandFloatXY(mins[1], maxs[1]), m_Rand.RandFloatXY(mins[2], maxs[2]));
			GZ_CaveDecoHit spot = Probe(p);
			if (!spot)
				continue;

			float near = 1000;
			foreach (vector centre : wet)
				near = Math.Min(near, vector.DistanceXZ(p, centre));

			if (near > 3.5 && m_Rand.RandFloat01() > 0.12)
				continue;

			float roll = m_Rand.RandFloat01();
			bool ok;
			if (link)
			{
				if (roll < 0.6)
					ok = Hang(spot, "Straws");
				else
					ok = Pair(spot, false);
			}
			else if (roll < 0.11)
				ok = Column(spot);
			else if (roll < 0.43)
				ok = Pair(spot, false);
			else if (roll < 0.49)
				ok = Hang(spot, "Straws");
			else if (roll < 0.55)
				ok = Hang(spot, "Curtain");
			else if (roll < 0.71)
				ok = Flow(spot);
			else if (roll < 0.81)
				ok = Stand(spot, "Boulders");
			else if (roll < 0.89)
				ok = Stand(spot, "Candles");
			else
				ok = Stand(spot, "Gour");

			if (ok)
				placed++;
		}

		PrintFormat("GZ_CaveDeco: %1 at %2: %3 entities in %4 of %5 groups, %6 openings kept free", model, origin, m_iMade, placed, groups, m_aOpenings.Count());
	}
}
