//! Furnishes the dug tunnel rooms (TT_Room_*): each room gets its own kind of things in a random arrangement, wall niches included.
//!
//! Plugins > GZ Room Decorate: for the selected rooms, for all rooms, or (switch) whenever the snap tool places a room.
//! How: rays against the room find floor, walls, ledges and niches; doors and the walking lines between them stay free. What goes into
//! which room, the walking lines and the niches are in GZ_RoomDecoAssets.c (generated, see Docs/blender/rooms_rework/room_deco.py; the
//! same placement runs offline against the room models in room_deco_sim.py: change both together).
//! The things are normal entities named GZR_<room place>_<n> in the current layer: move or delete them by hand as you like. The same room
//! at the same place with the same seed gets the same arrangement; decorating a room again replaces its old things.

//! One thing that is placed, in room space (the room prefab's own axes)
class GZ_RoomDecoItem
{
	ref GZ_RoomDecoAsset m_Asset;
	vector m_vPos;		//!< pivot
	vector m_vSide;		//!< the thing's axes
	vector m_vUp;
	vector m_vFront;
	vector m_vMid;		//!< middle of the footprint
	vector m_vFlatSide;	//!< level axes of the footprint
	vector m_vFlatFront;
	float m_fHalfWidth;
	float m_fHalfDepth;
	float m_fBottom;
	float m_fTop;
	bool m_bThin;		//!< carpets and litter: other things may stand on them
	bool m_bOnFloor;
	int m_iHead = 1;	//!< beds: which end the pillow is at
}

[WorkbenchPluginAttribute(name: "GZ Room Decorate", description: "Furnishes tunnel rooms with a random arrangement that suits each room (selection, all, or automatically when a room is placed)", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF4B8)]
class GZ_RoomDecoPlugin : WorldEditorPlugin
{
	static const string PREFIX = "GZR_";
	static const int TRIES = 400;

	[Attribute("0", UIWidgets.CheckBox, "Decorate rooms when the snap tool places them", category: "Rooms")]
	protected bool m_bDecorateOnPlace;

	[Attribute("1.0", UIWidgets.EditBox, "How much: 1 = as planned for each room, 0.5 = half, 2 = double", category: "Rooms")]
	protected float m_fAmount;

	[Attribute("1", UIWidgets.CheckBox, "Put things into the wall niches", category: "Rooms")]
	protected bool m_bNiches;

	[Attribute("0", UIWidgets.EditBox, "Seed: another number gives another arrangement", category: "Rooms")]
	protected int m_iSeed;

	[Attribute("0", UIWidgets.CheckBox, "Log what found no place", category: "Rooms")]
	protected bool m_bLog;

	protected static bool s_bAttached;
	protected static int s_iSigns = -1;	//!< which signs the editor wants on the three angles, found by reading the first thing back

	protected WorldEditorAPI m_Api;
	protected BaseWorld m_World;
	protected ref map<string, ref GZ_RoomDecoAsset> m_mAssets = new map<string, ref GZ_RoomDecoAsset>();
	protected ref RandomGenerator m_Rand = new RandomGenerator();
	protected ref array<IEntity> m_aParts = {};
	protected ref array<ref GZ_RoomDecoItem> m_aItems = {};
	protected ref GZ_RoomDecoRoom m_Room;
	protected vector m_aRoomMat[4];
	protected int m_iWalkLines;	//!< the paths without the added lines to the doors
	protected float m_fFloor;	//!< floor height at the spot being tried
	protected int m_iBadAngles;

	protected static GZ_RoomDecoPlugin s_Instance;

	//------------------------------------------------------------------------------------------------
	void GZ_RoomDecoPlugin()
	{
		s_Instance = this;
		if (s_bAttached)
			return;

		GZ_CaveHook.s_OnPieceBuilt.Insert(OnPieceBuiltStatic);
		s_bAttached = true;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_RoomDecoPlugin()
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
		if (m_mAssets.IsEmpty())
			GZ_RoomDecoAssets.Fill(m_mAssets);

		return m_World != null;
	}

	//------------------------------------------------------------------------------------------------
	protected void OnPieceBuilt(IEntitySource src, string pieceName, int kind)
	{
		if (!m_bDecorateOnPlace || !src || !Init())
			return;

		array<IEntity> rooms = {};
		IEntity piece = m_Api.SourceToEntity(src);
		if (piece)
			Collect(piece, rooms);

		if (!rooms.IsEmpty())
			DecorateAll(rooms);
	}

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		Workbench.ScriptDialog("GZ Room Decorate", "Select one or more tunnel rooms, then choose. The things go into the current layer.", this);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Close", true)]
	protected void Close()
	{
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Decorate selected rooms")]
	protected void DecorateSelected()
	{
		if (!Init())
			return;

		array<IEntity> rooms = {};
		Selected(rooms);
		DecorateAll(rooms);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Selected rooms: new arrangement")]
	protected void ShuffleSelected()
	{
		if (!Init())
			return;

		m_iSeed = Math.RandomInt(1, 100000);
		array<IEntity> rooms = {};
		Selected(rooms);
		DecorateAll(rooms);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Decorate all rooms")]
	protected void DecorateWorld()
	{
		if (!Init())
			return;

		array<IEntity> rooms = {};
		int count = m_Api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_Api.GetEditorEntity(i);
			if (!src)
				continue;

			IEntity e = m_Api.SourceToEntity(src);
			if (e)
				Collect(e, rooms);
		}

		DecorateAll(rooms);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Clear selected rooms")]
	protected void ClearSelected()
	{
		if (!Init())
			return;

		array<IEntity> rooms = {};
		Selected(rooms);
		int n;
		m_Api.BeginEntityAction("GZ room decoration: clear");
		foreach (IEntity room : rooms)
			n += Delete(PREFIX + Owner(room) + "_");

		m_Api.EndEntityAction();
		PrintFormat("GZ_RoomDeco: %1 things removed from %2 rooms", n, rooms.Count());
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Clear all rooms")]
	protected void ClearAll()
	{
		if (!Init())
			return;

		m_Api.BeginEntityAction("GZ room decoration: clear all");
		int n = Delete(PREFIX);
		m_Api.EndEntityAction();
		PrintFormat("GZ_RoomDeco: %1 things removed", n);
	}

	//------------------------------------------------------------------------------------------------
	protected void Selected(notnull array<IEntity> rooms)
	{
		int count = m_Api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			IEntity e = m_Api.SourceToEntity(m_Api.GetSelectedEntity(i));
			if (e)
				Collect(e, rooms);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The name of the entity's model without path and ending
	protected static string Model(IEntity e)
	{
		VObject mesh = e.GetVObject();
		if (!mesh)
			return string.Empty;

		string model = FilePath.StripPath(mesh.GetResourceName());
		int n = model.Length();
		if (n > 4 && model.Substring(n - 4, 4) == ".xob")
			model = model.Substring(0, n - 4);

		return model;
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(IEntity e, notnull array<IEntity> rooms)
	{
		string model = Model(e);
		if (model.Contains("TT_Room") && rooms.Find(e) == -1 && GZ_RoomDecoAssets.Room(model))
			rooms.Insert(e);

		IEntity child = e.GetChildren();
		while (child)
		{
			Collect(child, rooms);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static string Owner(IEntity room)
	{
		vector mat[4];
		room.GetWorldTransform(mat);
		int ix = Math.Round(mat[3][0] * 10);
		int iy = Math.Round(mat[3][1] * 10);
		int iz = Math.Round(mat[3][2] * 10);
		return ix.ToString() + "_" + iy.ToString() + "_" + iz.ToString();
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
	protected void DecorateAll(notnull array<IEntity> rooms)
	{
		if (rooms.IsEmpty())
		{
			Print("GZ_RoomDeco: no tunnel room found (select a room of Prefabs/Tunnels/Rooms)", LogLevel.WARNING);
			return;
		}

		int total;
		m_Api.BeginEntityAction("GZ room decoration");
		foreach (IEntity room : rooms)
			total += Decorate(room);

		m_Api.EndEntityAction();
		PrintFormat("GZ_RoomDeco: %1 things in %2 rooms, seed %3", total, rooms.Count(), m_iSeed);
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
	protected int Decorate(notnull IEntity room)
	{
		string model = Model(room);
		m_Room = GZ_RoomDecoAssets.Room(model);
		if (!m_Room)
			return 0;

		string owner = Owner(room);
		Delete(PREFIX + owner + "_");
		room.GetWorldTransform(m_aRoomMat);
		m_aParts.Clear();
		AddParts(room);
		m_aItems.Clear();
		m_iBadAngles = 0;

		int ix = Math.Round(m_aRoomMat[3][0] * 10);
		int iy = Math.Round(m_aRoomMat[3][1] * 10);
		int iz = Math.Round(m_aRoomMat[3][2] * 10);
		m_Rand.SetSeed(ix * 73856093 + iz * 19349663 + iy + m_iSeed * 83492791);

		// each door hangs on the nearest point of the walking lines
		m_iWalkLines = m_Room.m_aPaths.Count();
		foreach (vector door : m_Room.m_aDoors)
		{
			vector near = door;
			float best = 1000;
			for (int p = 0; p < m_iWalkLines; p++)
			{
				foreach (vector point : m_Room.m_aPaths[p])
				{
					float far = vector.DistanceXZ(point, door);
					if (far < best)
					{
						best = far;
						near = point;
					}
				}
			}

			array<vector> line = {};
			line.Insert(door);
			line.Insert(near);
			m_Room.m_aPaths.Insert(line);
		}

		float amount = Math.Clamp(m_fAmount, 0, 4);
		string missing;
		foreach (GZ_RoomDecoRule rule : m_Room.m_aRules)
		{
			if (rule.m_sHow == "NICHE" && !m_bNiches)
				continue;

			int want = Math.Round(m_Rand.RandInt(rule.m_iLeast, rule.m_iMost + 1) * amount);
			int got;
			for (int i = 0; i < want; i++)
			{
				for (int t = 0; t < TRIES; t++)
				{
					GZ_RoomDecoAsset asset = m_mAssets.Get(rule.m_aAssets[m_Rand.RandInt(0, rule.m_aAssets.Count())]);
					if (!asset)
						continue;

					GZ_RoomDecoItem item = Attempt(rule, asset);
					if (!item)
						continue;

					if (m_Rand.RandFloat01() < 0.5)
						item.m_iHead = -1;

					m_aItems.Insert(item);
					got++;
					break;
				}
			}

			if (got < want)
				missing += string.Format(" %1 %2 %3/%4;", rule.m_sHow, rule.m_aAssets[0], got, want);
		}

		int made;
		foreach (GZ_RoomDecoItem placed : m_aItems)
		{
			if (Spawn(placed, PREFIX + owner + "_" + made.ToString()))
				made++;
		}

		PrintFormat("GZ_RoomDeco: %1 at %2: %3 things, %4 niches known", model, m_aRoomMat[3], made, m_Room.m_aNiches.Count());
		if (m_bLog && missing != string.Empty)
			Print("GZ_RoomDeco: no place for:" + missing);

		if (m_iBadAngles > 0)
			PrintFormat("GZ_RoomDeco: %1 things could not be turned as planned", m_iBadAngles, level: LogLevel.WARNING);

		return made;
	}

	//------------------------------------------------------------------------------------------------
	protected static float Sign(int signs, int axis)
	{
		if ((signs >> axis) & 1)
			return -1;

		return 1;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Spawn(notnull GZ_RoomDecoItem item, string name)
	{
		vector pos = item.m_vPos.Multiply4(m_aRoomMat);
		IEntitySource src = m_Api.CreateEntity(item.m_Asset.m_sPrefab, name, m_Api.GetCurrentEntityLayerId(), null, pos, vector.Zero);
		if (!src)
			return false;

		if (item.m_Asset.m_fScale != 1)
			m_Api.SetVariableValue(src, null, "scale", item.m_Asset.m_fScale.ToString());

		vector axes[3];
		axes[0] = item.m_vSide.Multiply3(m_aRoomMat).Normalized();
		axes[1] = item.m_vUp.Multiply3(m_aRoomMat).Normalized();
		axes[2] = item.m_vFront.Multiply3(m_aRoomMat).Normalized();
		vector ypr = Math3D.MatrixToAngles(axes);
		vector angles = Vector(ypr[1], ypr[0], ypr[2]);

		// the known signs first, then all eight until the thing stands as planned
		for (int attempt = -1; attempt < 8; attempt++)
		{
			int signs = attempt;
			if (attempt < 0)
			{
				if (s_iSigns < 0)
					continue;

				signs = s_iSigns;
			}

			vector tryAngles = Vector(angles[0] * Sign(signs, 0), angles[1] * Sign(signs, 1), angles[2] * Sign(signs, 2));
			m_Api.SetVariableValue(src, null, "angles", tryAngles.ToString(false));
			IEntity entity = m_Api.SourceToEntity(src);
			if (!entity)
				return true;

			vector placed[4];
			entity.GetWorldTransform(placed);
			if (vector.Dot(placed[1].Normalized(), axes[1]) > 0.9995 && vector.Dot(placed[2].Normalized(), axes[2]) > 0.9995)
			{
				s_iSigns = signs;
				return true;
			}
		}

		m_iBadAngles++;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	// rays and distances, all in room space
	//------------------------------------------------------------------------------------------------
	protected bool Ray(vector from, vector to, out vector hit, out vector normal)
	{
		TraceParam trace = new TraceParam();
		trace.Start = from.Multiply4(m_aRoomMat);
		trace.End = to.Multiply4(m_aRoomMat);
		trace.Flags = TraceFlags.ENTS;
		trace.IncludeArray = m_aParts;
		float f = m_World.TraceMove(trace, null);
		if (f >= 1)
			return false;

		hit = from + (to - from) * f;
		normal = trace.TraceNorm.InvMultiply3(m_aRoomMat);
		if (vector.Dot(normal, to - from) > 0)
			normal = normal * -1;

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Blocked(vector from, vector to)
	{
		vector hit, n;
		return Ray(from, to, hit, n);
	}

	//------------------------------------------------------------------------------------------------
	protected static vector Up(float height)
	{
		return Vector(0, height, 0);
	}

	//------------------------------------------------------------------------------------------------
	protected static vector Level(vector v)
	{
		vector flat = Vector(v[0], 0, v[2]);
		if (flat.Length() < 0.0001)
			return vector.Forward;

		return flat.Normalized();
	}

	//------------------------------------------------------------------------------------------------
	//! The level direction to the right of a level front
	protected static vector SideOf(vector front)
	{
		return Vector(front[2], 0, -front[0]);
	}

	//------------------------------------------------------------------------------------------------
	protected vector Turn(vector v, float degrees)
	{
		float a = m_Rand.RandFloatXY(-degrees, degrees) * Math.DEG2RAD;
		float c = Math.Cos(a);
		float s = Math.Sin(a);
		return Vector(v[0] * c + v[2] * s, 0, v[2] * c - v[0] * s);
	}

	//------------------------------------------------------------------------------------------------
	protected float PathDistance(vector p)
	{
		float best = 1000;
		foreach (array<vector> line : m_Room.m_aPaths)
		{
			for (int i = 1; i < line.Count(); i++)
			{
				vector a = line[i - 1];
				float dx = line[i][0] - a[0];
				float dz = line[i][2] - a[2];
				float t = ((p[0] - a[0]) * dx + (p[2] - a[2]) * dz) / Math.Max(dx * dx + dz * dz, 0.000001);
				t = Math.Clamp(t, 0, 1);
				float ox = p[0] - a[0] - t * dx;
				float oz = p[2] - a[2] - t * dz;
				best = Math.Min(best, Math.Sqrt(ox * ox + oz * oz));
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! A point `height` over a random spot of the walking lines and what a level ray from there hits
	protected bool Eye(float height, out vector eye, out vector dir, out vector hit, out vector normal)
	{
		array<vector> line = m_Room.m_aPaths[m_Rand.RandInt(0, m_iWalkLines)];
		int k = m_Rand.RandInt(0, line.Count() - 1);
		vector p = line[k] + (line[k + 1] - line[k]) * m_Rand.RandFloat01();
		vector ground, n;
		if (!Ray(p + Up(1.2), p - Up(1), ground, n) || n[1] < 0.7)
			return false;

		m_fFloor = ground[1];
		float a = m_Rand.RandFloatXY(0, Math.PI * 2);
		eye = ground + Up(height);
		dir = Vector(Math.Cos(a), 0, Math.Sin(a));
		return Ray(eye, eye + dir * 12, hit, normal);
	}

	//------------------------------------------------------------------------------------------------
	//! Pivot for a thing with its back to the wall round `hit`; false where the wall is too uneven or open
	protected bool Snap(notnull GZ_RoomDecoAsset asset, vector hit, vector front, float y, notnull array<float> heights, float most, out vector pivot)
	{
		vector side = SideOf(front);
		float near = -9;
		float far = 9;
		for (int k = -1; k <= 1; k++)
		{
			float across = 0;
			if (k < 0)
				across = asset.m_vMin[0] * 0.95;
			else if (k > 0)
				across = asset.m_vMax[0] * 0.95;

			foreach (float h : heights)
			{
				vector q = Vector(hit[0], y + h, hit[2]) + side * across;
				vector wall, n;
				if (!Ray(q + front * 0.5, q - front * 0.6, wall, n))
					return false;

				float off = vector.Dot(wall - q, front);
				near = Math.Max(near, off);
				far = Math.Min(far, off);
			}
		}

		if (near - far > most)
			return false;

		pivot = Vector(hit[0], y, hit[2]) + front * (near + 0.015 - asset.m_vMin[2]);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected static bool Overlap(notnull GZ_RoomDecoItem a, notnull GZ_RoomDecoItem b)
	{
		vector d = b.m_vMid - a.m_vMid;
		d[1] = 0;
		for (int i = 0; i < 4; i++)
		{
			vector axis = a.m_vFlatSide;
			if (i == 1)
				axis = a.m_vFlatFront;
			else if (i == 2)
				axis = b.m_vFlatSide;
			else if (i == 3)
				axis = b.m_vFlatFront;

			float ra = a.m_fHalfWidth * Math.AbsFloat(vector.Dot(axis, a.m_vFlatSide)) + a.m_fHalfDepth * Math.AbsFloat(vector.Dot(axis, a.m_vFlatFront));
			float rb = b.m_fHalfWidth * Math.AbsFloat(vector.Dot(axis, b.m_vFlatSide)) + b.m_fHalfDepth * Math.AbsFloat(vector.Dot(axis, b.m_vFlatFront));
			if (Math.AbsFloat(vector.Dot(d, axis)) > ra + rb + 0.02)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Taken(notnull GZ_RoomDecoItem item, GZ_RoomDecoItem parent)
	{
		foreach (GZ_RoomDecoItem o : m_aItems)
		{
			if (o == parent || (o.m_bThin && o.m_bOnFloor && !item.m_bThin))
				continue;

			// two carpets never lie over each other; everything else may pass above or below
			bool sameLayer = item.m_bThin && o.m_bThin && (item.m_bOnFloor == o.m_bOnFloor);
			if (!sameLayer && (item.m_fBottom > o.m_fTop - 0.01 || o.m_fBottom > item.m_fTop - 0.01))
				continue;

			if (Overlap(item, o))
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The thing with its pivot over `pos`, front = its +Z side: seated on what is below, or null if it does not fit there.
	//! parent = it stands on that thing instead; niche = small thing in a niche, stands upright; onPath = may lie on walking lines
	protected GZ_RoomDecoItem Fit(notnull GZ_RoomDecoAsset asset, vector pos, vector front, float tolerance = 1, bool onPath = false, bool niche = false, GZ_RoomDecoItem parent = null)
	{
		vector lo = asset.m_vMin;
		vector hi = asset.m_vMax;
		vector side = SideOf(front);
		float height = hi[1] - lo[1];
		bool thin = height < 0.06;
		float reach = 0.9;
		if (thin)
			reach = 1;

		array<vector> pts = {};
		pts.Insert(pos + side * (lo[0] * reach) + front * (lo[2] * reach));
		pts.Insert(pos + side * (lo[0] * reach) + front * (hi[2] * reach));
		pts.Insert(pos + side * (hi[0] * reach) + front * (lo[2] * reach));
		pts.Insert(pos + side * (hi[0] * reach) + front * (hi[2] * reach));
		float midX = (lo[0] + hi[0]) * 0.5;
		float midZ = (lo[2] + hi[2]) * 0.5;
		vector mid = pos + side * midX + front * midZ;

		GZ_RoomDecoItem item = new GZ_RoomDecoItem();
		item.m_Asset = asset;
		item.m_vMid = mid;
		item.m_vFlatSide = side;
		item.m_vFlatFront = front;
		item.m_fHalfWidth = (hi[0] - lo[0]) * 0.5;
		item.m_fHalfDepth = (hi[2] - lo[2]) * 0.5;
		item.m_bThin = thin;
		item.m_bOnFloor = (parent == null);

		vector g, n;
		if (niche)
		{
			// a niche floor is small and rarely quite level: upright on the inner part of its foot
			float low = 1000;
			float high = -1000;
			for (int c = -1; c < 4; c++)
			{
				vector foot = mid;
				if (c >= 0)
					foot = mid + (pts[c] - mid) * 0.55;

				if (!Ray(foot + Up(0.1), foot - Up(0.2), g, n) || n[1] < 0.6)
					return null;

				low = Math.Min(low, g[1]);
				high = Math.Max(high, g[1]);
			}

			if (high - low > 0.035)
				return null;

			item.m_vUp = vector.Up;
			item.m_vPos = Vector(pos[0], (low + high) * 0.5 - lo[1], pos[2]);
		}
		else if (parent)
		{
			item.m_vUp = parent.m_vUp;
			item.m_vPos = pos - parent.m_vUp * lo[1];
		}
		else if (!Seat(item, pts, pos, reach, tolerance))
		{
			return null;
		}

		item.m_vFront = (front - item.m_vUp * vector.Dot(front, item.m_vUp)).Normalized();
		item.m_vSide = (item.m_vUp * item.m_vFront).Normalized();
		float base = item.m_vPos[1] + lo[1];
		item.m_fBottom = base;
		item.m_fTop = base + height;

		// nothing of the room inside it: level rays from the middle to the rim, one up
		if (!parent || height > 0.15)
		{
			for (int k = 0; k < 2; k++)
			{
				float y = base + Math.Min(0.1, height * 0.6) + 0.03;
				if (k == 1)
					y = base + height * 0.92 + 0.02;

				vector from = Vector(mid[0], y, mid[2]);
				foreach (vector corner : pts)
				{
					if (Blocked(from, Vector(corner[0], y, corner[2])))
						return null;
				}

				if (Blocked(from, from + side * item.m_fHalfWidth) || Blocked(from, from - side * item.m_fHalfWidth))
					return null;

				if (Blocked(from, from + front * item.m_fHalfDepth) || Blocked(from, from - front * item.m_fHalfDepth))
					return null;
			}

			if (Blocked(Vector(mid[0], base + 0.04, mid[2]), Vector(mid[0], base + height + 0.05, mid[2])))
				return null;
		}

		// doors and walking lines stay free
		if (!parent && !niche && !onPath && base < m_fFloor + 0.3)
		{
			array<vector> test = {};
			test.InsertAll(pts);
			test.Insert(mid);
			test.Insert((pts[0] + pts[1]) * 0.5);
			test.Insert((pts[2] + pts[3]) * 0.5);
			test.Insert((pts[0] + pts[2]) * 0.5);
			test.Insert((pts[1] + pts[3]) * 0.5);
			foreach (vector q : test)
			{
				if (PathDistance(q) < GZ_RoomDecoAssets.PATH_FREE)
					return null;

				foreach (vector door : m_Room.m_aDoors)
				{
					if (vector.DistanceXZ(q, door) < GZ_RoomDecoAssets.DOOR_FREE)
						return null;
				}
			}
		}

		if (Taken(item, parent))
			return null;

		return item;
	}

	//------------------------------------------------------------------------------------------------
	//! Height and tilt on uneven ground. Solid things sink in a little so that no edge floats, carpets lie on the highest spot
	protected bool Seat(notnull GZ_RoomDecoItem item, notnull array<vector> pts, vector pos, float reach, float tolerance)
	{
		vector mid = item.m_vMid;
		vector side = item.m_vFlatSide;
		vector front = item.m_vFlatFront;
		float hw = item.m_fHalfWidth;
		float hd = item.m_fHalfDepth;
		float size = Math.Max(hw, hd);
		bool large = size > 0.45;
		array<vector> feet = {};
		feet.InsertAll(pts);
		feet.Insert(mid);
		if (large)
		{
			feet.Insert((pts[0] + pts[1]) * 0.5);
			feet.Insert((pts[2] + pts[3]) * 0.5);
			feet.Insert((pts[0] + pts[2]) * 0.5);
			feet.Insert((pts[1] + pts[3]) * 0.5);
		}

		array<float> ys = {};
		vector g, n;
		foreach (vector q : feet)
		{
			if (!Ray(q + Up(0.3), q - Up(0.45), g, n) || n[1] < 0.75)
				return false;

			ys.Insert(g[1]);
		}

		// a step or bump under a carpet shows between the corners too
		if (item.m_bThin && large)
		{
			for (int i = 1; i < 6; i++)
			{
				for (int j = 1; j < 6; j++)
				{
					vector spot = pts[0] + (pts[2] - pts[0]) * (i / 6.0) + (pts[1] - pts[0]) * (j / 6.0);
					float want = ys[0] + (ys[2] - ys[0]) * (i / 6.0) + (ys[1] - ys[0]) * (j / 6.0);
					if (!Ray(spot + Up(0.3), spot - Up(0.45), g, n) || Math.AbsFloat(g[1] - want) > 0.055)
						return false;
				}
			}
		}

		float sx = (ys[2] + ys[3] - ys[0] - ys[1]) * 0.5 / Math.Max(0.05, 2 * reach * hw);
		float sz = (ys[1] + ys[3] - ys[0] - ys[2]) * 0.5 / Math.Max(0.05, 2 * reach * hd);
		float plane = (ys[0] + ys[1] + ys[2] + ys[3]) * 0.25;
		float twist = Math.Max(Math.AbsFloat(ys[0] + ys[3] - ys[1] - ys[2]) * 0.25, Math.AbsFloat(ys[4] - plane));
		if (large)
		{
			float kx = sx * reach * hw;
			float kz = sz * reach * hd;
			twist = Math.Max(twist, Math.AbsFloat(ys[5] - plane + kx));
			twist = Math.Max(twist, Math.AbsFloat(ys[6] - plane - kx));
			twist = Math.Max(twist, Math.AbsFloat(ys[7] - plane + kz));
			twist = Math.Max(twist, Math.AbsFloat(ys[8] - plane - kz));
		}

		if (Math.Sqrt(sx * sx + sz * sz) > 0.2 || twist > Math.Min(0.055, 0.02 + 0.03 * size) * tolerance)
			return false;

		item.m_vUp = (vector.Up - side * sx - front * sz).Normalized();
		float rise = -Math.Min(0.02, 0.008 + twist * 0.5);
		if (item.m_bThin)
			rise = twist;

		// the plane's height under the pivot, which is not always the middle
		float px = vector.Dot(pos - mid, side);
		float pz = vector.Dot(pos - mid, front);
		vector p = Vector(pos[0], plane + sx * px + sz * pz, pos[2]);
		item.m_vPos = p + item.m_vUp * (rise - item.m_Asset.m_vMin[1]);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_RoomDecoItem FindParent(notnull GZ_RoomDecoRule rule)
	{
		array<GZ_RoomDecoItem> fitting = {};
		foreach (GZ_RoomDecoItem i : m_aItems)
		{
			if (rule.m_aOn.Contains(i.m_Asset.m_sName))
				fitting.Insert(i);
		}

		if (fitting.IsEmpty())
			return null;

		return fitting[m_Rand.RandInt(0, fitting.Count())];
	}

	//------------------------------------------------------------------------------------------------
	protected static bool InZone(notnull GZ_RoomDecoRule rule, vector p)
	{
		if (!rule.m_bZone)
			return true;

		return p[0] >= rule.m_vZoneMin[0] && p[0] <= rule.m_vZoneMax[0] && p[2] >= rule.m_vZoneMin[2] && p[2] <= rule.m_vZoneMax[2];
	}

	//------------------------------------------------------------------------------------------------
	//! One try at one random spot
	protected GZ_RoomDecoItem Attempt(notnull GZ_RoomDecoRule rule, notnull GZ_RoomDecoAsset asset)
	{
		string how = rule.m_sHow;
		if (how == "ON")
			return PutOn(rule, asset);

		if (how == "ROUND")
			return PutRound(rule, asset);

		if (how == "NICHE")
			return PutNiche(asset);

		float height = 0.5;
		if (how == "WALL")
			height = 0.3;
		else if (how == "FLOOR")
			height = 0.4;
		else if (how == "LEDGE")
			height = m_Rand.RandFloatXY(0.35, 1.6);
		else if (how == "HANG")
			height = 1.5;

		vector eye, dir, hit, n, pos;
		if (!Eye(height, eye, dir, hit, n))
			return null;

		float dist = vector.Distance(eye, hit);
		vector front = Level(n);
		float width = asset.m_vMax[0] - asset.m_vMin[0];
		float depth = asset.m_vMax[2] - asset.m_vMin[2];
		float half = Math.Max(width, depth) * 0.5;

		if (how == "FLAT" || how == "MID")
		{
			pos = eye + dir * (dist * Math.Sqrt(m_Rand.RandFloat01()));
			if (!InZone(rule, pos))
				return null;

			pos[1] = m_fFloor;
			return Fit(asset, pos, Turn(front, 10), 1.2, (how == "FLAT"));
		}

		if (!InZone(rule, hit))
			return null;

		if (how == "FLOOR")
		{
			float along = dist - half - m_Rand.RandFloatXY(0.03, 0.7);
			if (along < 0)
				return null;

			pos = eye + dir * along;
			pos[1] = m_fFloor;
			return Fit(asset, pos, Turn(front, 180));
		}

		array<float> heights = {};
		if (how == "WALL")
		{
			if (Math.AbsFloat(n[1]) > 0.6)
				return null;

			front = Turn(front, 4);
			heights.Insert(0.15);
			heights.Insert(0.5);
			heights.Insert(Math.Max(0.9, asset.m_vMax[1]));
			if (!Snap(asset, hit, front, m_fFloor, heights, 0.35, pos))
				return null;

			return Fit(asset, pos, front);
		}

		if (how == "HANG")
		{
			if (Math.AbsFloat(n[1]) > 0.35)
				return null;

			heights.Insert(0);
			heights.Insert(0.5);
			heights.Insert(1);
			if (!Snap(asset, hit, front, m_fFloor + 1, heights, 0.14, pos) || PathDistance(pos) < 0.3)
				return null;

			GZ_RoomDecoItem flat = new GZ_RoomDecoItem();
			flat.m_Asset = asset;
			flat.m_vPos = pos;
			flat.m_vMid = pos;
			flat.m_vFront = front;
			flat.m_vUp = vector.Up;
			flat.m_vSide = SideOf(front);
			flat.m_vFlatSide = flat.m_vSide;
			flat.m_vFlatFront = front;
			flat.m_fHalfWidth = width * 0.5;
			flat.m_fHalfDepth = 0.05;
			flat.m_fBottom = pos[1] + asset.m_vMin[1];
			flat.m_fTop = pos[1] + asset.m_vMax[1];
			if (Taken(flat, null))
				return null;

			return flat;
		}

		// LEDGE: down from a point a little before the wall
		vector ledge, up;
		vector q = eye + dir * (dist - m_Rand.RandFloatXY(0.05, 0.8));
		if (!Ray(q, q - Up(1.5), ledge, up) || up[1] < 0.75)
			return null;

		float over = ledge[1] - m_fFloor;
		if (over < 0.25 || over > 1.5)
			return null;

		if (depth > 1.2 * width)
		{
			front = SideOf(front);	// long along Z: turned so that it lies along the wall
		}
		else if (half > 0.5)
		{
			front = Turn(front, 3);
			heights.Insert(0.1);
			heights.Insert(0.3);
			if (!Snap(asset, hit, front, ledge[1], heights, 0.3, pos))
				return null;

			return Fit(asset, pos, front, 1.6);
		}

		return Fit(asset, ledge, Turn(front, 25));
	}

	//------------------------------------------------------------------------------------------------
	//! On top of a thing that is already there
	protected GZ_RoomDecoItem PutOn(notnull GZ_RoomDecoRule rule, notnull GZ_RoomDecoAsset asset)
	{
		GZ_RoomDecoItem p = FindParent(rule);
		if (!p)
			return null;

		vector lo = asset.m_vMin;
		vector hi = asset.m_vMax;
		float spareX = p.m_fHalfWidth - (hi[0] - lo[0]) * 0.5;
		float spareZ = p.m_fHalfDepth - (hi[2] - lo[2]) * 0.5;
		if (Math.Min(spareX, spareZ) < -0.06)
			return null;

		spareX = Math.Max(0, spareX - 0.02);
		spareZ = Math.Max(0, spareZ - 0.02);
		float x = m_Rand.RandFloatXY(-spareX, spareX);
		float z = m_Rand.RandFloatXY(-spareZ, spareZ);
		vector front = p.m_vFlatFront;
		float turn = 35;
		float top = p.m_Asset.m_vMax[1];
		if (p.m_Asset.m_sName == "Bed")
		{
			turn = 12;
			top -= 0.015;	// the mattress gives
			if (asset.m_sName.Contains("Pillow"))
			{
				x = spareX * p.m_iHead;
				z = m_Rand.RandFloatXY(-0.3, 0.3) * spareZ;
				front = p.m_vFlatSide;
			}
			else if (asset.m_sName.Contains("Bolster"))
			{
				z = -spareZ;
			}
		}

		front = Turn(front, turn);
		vector side = SideOf(front);
		vector pos = p.m_vPos + p.m_vSide * ((p.m_Asset.m_vMin[0] + p.m_Asset.m_vMax[0]) * 0.5 + x);
		pos = pos + p.m_vFront * ((p.m_Asset.m_vMin[2] + p.m_Asset.m_vMax[2]) * 0.5 + z) + p.m_vUp * top;
		pos = pos - side * ((lo[0] + hi[0]) * 0.5) - front * ((lo[2] + hi[2]) * 0.5);
		return Fit(asset, pos, front, 1, false, false, p);
	}

	//------------------------------------------------------------------------------------------------
	//! On the floor round a thing that is already there, facing it
	protected GZ_RoomDecoItem PutRound(notnull GZ_RoomDecoRule rule, notnull GZ_RoomDecoAsset asset)
	{
		GZ_RoomDecoItem p = FindParent(rule);
		if (!p)
			return null;

		// a desk is used from its front, a low table from all sides
		float turn = 180;
		if (p.m_Asset.m_sName == "Table")
			turn = 20;

		vector d = Turn(p.m_vFlatFront, turn);
		float half = Math.Max(asset.m_vMax[0] - asset.m_vMin[0], asset.m_vMax[2] - asset.m_vMin[2]) * 0.5;
		float reach = p.m_fHalfWidth * Math.AbsFloat(vector.Dot(d, p.m_vFlatSide)) + p.m_fHalfDepth * Math.AbsFloat(vector.Dot(d, p.m_vFlatFront));
		vector pos = p.m_vMid + d * (reach + half + m_Rand.RandFloatXY(0.05, 0.22));
		pos[1] = p.m_fBottom;
		m_fFloor = p.m_fBottom;
		return Fit(asset, pos, Turn(d * -1, 15), 1.5);
	}

	//------------------------------------------------------------------------------------------------
	//! In a wall niche. The listed place is a hint: rays find its floor, sides and back as they are
	protected GZ_RoomDecoItem PutNiche(notnull GZ_RoomDecoAsset asset)
	{
		array<GZ_RoomDecoNiche> open = {};
		foreach (GZ_RoomDecoNiche n : m_Room.m_aNiches)
		{
			if (n.m_iFree > 0)
				open.Insert(n);
		}

		if (open.IsEmpty())
			return null;

		GZ_RoomDecoNiche niche = open[m_Rand.RandInt(0, open.Count())];
		vector front = niche.m_vFront.Normalized();
		vector side = SideOf(front);
		vector m = niche.m_vFloor + Up(0.1);
		vector back, right, left, normal;
		if (!Ray(m, m - front * 0.6, back, normal) || !Ray(m, m + side * 0.9, right, normal) || !Ray(m, m - side * 0.9, left, normal))
			return null;

		vector lo = asset.m_vMin;
		vector hi = asset.m_vMax;
		float behind = vector.Dot(m - back, front);
		float depth = (hi[2] - lo[2]) * 0.5;
		float spare = (vector.Distance(left, right) - 0.03) * 0.5 - (hi[0] - lo[0]) * 0.5;
		if (spare < 0 || depth * 2 > behind + niche.m_fDepth * 0.5 + 0.08)
			return null;

		vector pos = m + front * Math.Max(0, depth + 0.01 - behind);
		pos = pos + side * (vector.Dot((left + right) * 0.5 - m, side) + m_Rand.RandFloatXY(-spare, spare));
		pos = pos - side * ((lo[0] + hi[0]) * 0.5) - front * ((lo[2] + hi[2]) * 0.5);
		pos[1] = niche.m_vFloor[1];
		GZ_RoomDecoItem item = Fit(asset, pos, Turn(front, 20), 1, false, true);
		if (item)
			niche.m_iFree--;

		return item;
	}
}
