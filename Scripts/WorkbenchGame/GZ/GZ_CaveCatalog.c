#ifdef WORKBENCH
//! Catalog of the modular cave pieces for the cave kit of the GZ tool (rooms, link pieces, ring mouthpieces, plugs) and the placement maths.
//!
//! The catalog is a text file written by Docs/blender/caves/cave_catalog_export.py from the generator JSONs: $profile:GZ_CaveCatalog.txt.
//! It is NOT measured from the models (the pieces' sockets are Blender empties; whether they arrive as bones in the xob is not known),
//! so the file holds the numbers of the generators, in the Blender frame of each model. This script converts them to the Enfusion frame
//! (x, z, y): Blender (x, y, z) -> Enfusion (x, z, y), a Blender heading (azimuth, 0 = +x, 90 = +y) -> the Enfusion direction (cos, 0, sin).
//! Rotations use the same convention as GZ_TunnelGrower: Rot(v, yaw) turns x towards -z, the yaw of a direction is atan2(x, z), the entity's
//! angleY is that yaw (GZ_CaveBuildTool checks this with the first piece it places and flips the sign if the editor disagrees).

//! One socket of a link or plug piece: where it sits on the model and the direction from the room into the piece
class GZ_CaveSock
{
	string m_sId;
	vector m_vPos;
	vector m_vInto;
}

//! One outlet of a room: the floor point and the direction out of the room (unit, horizontal)
class GZ_CaveOutlet
{
	int m_iIndex;
	vector m_vFloor;
	vector m_vOut;
}

//! A room, a link or a plug of the catalog
class GZ_CavePiece
{
	static const int KIND_ROOM = 0;
	static const int KIND_LINK = 1;
	static const int KIND_PLUG = 2;
	static const int KIND_MOUTH = 3;

	int m_iKind;
	string m_sName;
	string m_sPrefab;			// "" = not installed yet
	bool m_bHasPrefab;			// the prefab can be loaded
	int m_iNumber;				// link piece number 1..10
	string m_sVariant;			// links: straight, left, right; plugs: the plug's name; mouths: the ring class S, C, P
	float m_fBend;
	string m_sClasses;			// links: S walk, C crouch, P prone: the routes that exist; mouths: the ring class S, C, P
	float m_fX0;				// room: footprint; link: box. Enfusion local (x, z)
	float m_fZ0;
	float m_fX1;
	float m_fZ1;
	ref array<ref GZ_CaveSock> m_aSocks = {};
	ref array<ref GZ_CaveOutlet> m_aOutlets = {};

	//------------------------------------------------------------------------------------------------
	//! W walk-through (the standing route exists), C crouch, P prone: how a player gets through
	string ClassLetter()
	{
		if (m_sClasses.Contains("S"))
			return "W";

		if (m_sClasses.Contains("C"))
			return "C";

		return "P";
	}

	//------------------------------------------------------------------------------------------------
	//! "07 Porch" for a link, "Bubble" for a room, "Apron" for a plug, "S 01 Fissure" for a mouthpiece
	string ShortName()
	{
		string text = m_sName;
		text.Replace("TT_", "");
		text.Replace("Cave_Link_", "");
		text.Replace("Cave_Shell_", "");
		text.Replace("Cave_Plug_", "");
		text.Replace("Adapter_Mouth_", "");
		text.Replace("_Left", "");
		text.Replace("_Right", "");
		text.Replace("_", " ");
		return text;
	}
}

class GZ_CavePlace
{
	//------------------------------------------------------------------------------------------------
	static vector Rot(vector v, float yaw)
	{
		float r = yaw * Math.DEG2RAD;
		float c = Math.Cos(r);
		float s = Math.Sin(r);
		return Vector(v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c);
	}

	//------------------------------------------------------------------------------------------------
	static float YawOf(vector dir)
	{
		return Math.Atan2(dir[0], dir[2]) * Math.RAD2DEG;
	}

	//------------------------------------------------------------------------------------------------
	//! An angle in -180..180
	static float Wrap(float angle)
	{
		return angle - 360 * Math.Round(angle / 360);
	}

	//------------------------------------------------------------------------------------------------
	//! The Blender frame of a generator file to the Enfusion frame
	static vector FromBlender(float x, float y, float z)
	{
		return Vector(x, z, y);
	}

	//------------------------------------------------------------------------------------------------
	static vector HeadingOfAzimuth(float azimuth)
	{
		float r = azimuth * Math.DEG2RAD;
		return Vector(Math.Cos(r), 0, Math.Sin(r));
	}

	//------------------------------------------------------------------------------------------------
	//! A link or plug socket (position and 'into' direction on its model) put on a place that wants a piece: the point and the heading out of the room.
	//! The piece is turned so its 'into' points the way the room's outlet looks out, and moved so the socket sits on the point (heights included)
	static void AttachSocket(vector point, vector heading, vector sockPos, vector sockInto, out vector pos, out float yaw)
	{
		yaw = Wrap(YawOf(heading) - YawOf(sockInto));
		pos = point - Rot(sockPos, yaw);
	}

	//------------------------------------------------------------------------------------------------
	//! A room (outlet floor point and outward direction on its model) put on a link's free socket: turned by a quarter turn step (0..3) times 90 degrees.
	//! res = how far the room's outlet heading is off the link's 'into' at that socket, degrees (a free yaw has none)
	static void AttachRoom(vector point, vector heading, GZ_CaveOutlet outlet, int step, bool freeYaw, out vector pos, out float yaw, out float res)
	{
		float ideal = Wrap(YawOf(heading) - YawOf(outlet.m_vOut));
		if (freeYaw)
		{
			yaw = ideal;
			res = 0;
		}
		else
		{
			yaw = Wrap(90 * step);
			res = Wrap(YawOf(outlet.m_vOut) + yaw - YawOf(heading));
		}

		pos = point - Rot(outlet.m_vFloor, yaw);
	}

	//------------------------------------------------------------------------------------------------
	//! The four corners of a rectangle given in a piece's local (x, z), as the piece stands (y = the piece's height + lift)
	static void RectCorners(float x0, float z0, float x1, float z1, vector pos, float yaw, float lift, notnull array<vector> corners)
	{
		corners.Clear();
		corners.Insert(pos + Rot(Vector(x0, lift, z0), yaw));
		corners.Insert(pos + Rot(Vector(x1, lift, z0), yaw));
		corners.Insert(pos + Rot(Vector(x1, lift, z1), yaw));
		corners.Insert(pos + Rot(Vector(x0, lift, z1), yaw));
	}

	//------------------------------------------------------------------------------------------------
	//! Is the point (x, z) inside the convex quad? (either winding)
	static bool InQuad(float px, float pz, notnull array<vector> quad)
	{
		bool positive = false;
		bool negative = false;
		for (int i = 0; i < 4; i++)
		{
			vector a = quad[i];
			vector b = quad[(i + 1) % 4];
			float cross = (b[0] - a[0]) * (pz - a[2]) - (b[2] - a[2]) * (px - a[0]);
			if (cross > 0)
				positive = true;
			else if (cross < 0)
				negative = true;
		}

		return !(positive && negative);
	}

	//------------------------------------------------------------------------------------------------
	//! The area where two quads overlap, square metres, by sampling the first one on a grid (step metres). Rough: for a warning, not a measurement
	static float OverlapArea(notnull array<vector> a, notnull array<vector> b, float step)
	{
		float minX = 1000000;
		float maxX = -1000000;
		float minZ = 1000000;
		float maxZ = -1000000;
		float bMinX = 1000000;
		float bMaxX = -1000000;
		float bMinZ = 1000000;
		float bMaxZ = -1000000;
		for (int i = 0; i < 4; i++)
		{
			minX = Math.Min(minX, a[i][0]);
			maxX = Math.Max(maxX, a[i][0]);
			minZ = Math.Min(minZ, a[i][2]);
			maxZ = Math.Max(maxZ, a[i][2]);
			bMinX = Math.Min(bMinX, b[i][0]);
			bMaxX = Math.Max(bMaxX, b[i][0]);
			bMinZ = Math.Min(bMinZ, b[i][2]);
			bMaxZ = Math.Max(bMaxZ, b[i][2]);
		}

		if (maxX < bMinX || bMaxX < minX || maxZ < bMinZ || bMaxZ < minZ)
			return 0;

		// only the part of the first one's box that lies in the second one's box needs sampling
		float fromX = Math.Max(minX, bMinX);
		float toX = Math.Min(maxX, bMaxX);
		float fromZ = Math.Max(minZ, bMinZ);
		float toZ = Math.Min(maxZ, bMaxZ);
		int count = 0;
		for (float px = fromX + step * 0.5; px < toX; px += step)
		{
			for (float pz = fromZ + step * 0.5; pz < toZ; pz += step)
			{
				if (InQuad(px, pz, a) && InQuad(px, pz, b))
					count++;
			}
		}

		return count * step * step;
	}
}

class GZ_CaveCatalog
{
	static const string FILE = "$profile:GZ_CaveCatalog.txt";

	ref array<ref GZ_CavePiece> m_aPieces = {};

	//------------------------------------------------------------------------------------------------
	//! The path of a resource name without the GUID, lower case ("prefabs/tunnels/tt/tt_cave_link_07_porch.et")
	static string PathOf(string name)
	{
		string path = name;
		int close = path.IndexOf("}");
		if (close >= 0)
			path = path.Substring(close + 1, path.Length() - close - 1);

		path.ToLower();
		return path;
	}

	//------------------------------------------------------------------------------------------------
	//! The piece whose prefab has this resource name (GUID ignored), -1 if none
	int IndexOfPrefab(string name)
	{
		string path = PathOf(name);
		foreach (int i, GZ_CavePiece piece : m_aPieces)
		{
			if (piece.m_sPrefab.IsEmpty())
				continue;

			if (PathOf(piece.m_sPrefab) == path)
				return i;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	int IndexOfName(string name)
	{
		foreach (int i, GZ_CavePiece piece : m_aPieces)
		{
			if (piece.m_sName == name)
				return i;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! Reads the file. False: it is not there or holds nothing. Pieces whose prefab cannot be loaded are kept but marked (m_bHasPrefab false)
	bool Load()
	{
		m_aPieces.Clear();
		if (!FileIO.FileExists(FILE))
			return false;

		FileHandle file = FileIO.OpenFile(FILE, FileMode.READ);
		if (!file)
			return false;

		string line;
		GZ_CavePiece current;
		while (file.ReadLine(line) >= 0)
		{
			line.Trim();
			if (line.IsEmpty() || line.IndexOf("#") == 0)
				continue;

			array<string> f = {};
			line.Split(";", f, false);
			string tag = f[0];
			if (tag == "ROOM" && f.Count() >= 8)
			{
				current = new GZ_CavePiece();
				current.m_iKind = GZ_CavePiece.KIND_ROOM;
				current.m_sName = f[1];
				current.m_sPrefab = f[2];
				// the footprint in the Blender frame (x, y) -> Enfusion local (x, z)
				current.m_fX0 = f[3].ToFloat();
				current.m_fZ0 = f[4].ToFloat();
				current.m_fX1 = f[5].ToFloat();
				current.m_fZ1 = f[6].ToFloat();
				m_aPieces.Insert(current);
			}
			else if (tag == "OUTLET" && f.Count() >= 6 && current && current.m_iKind == GZ_CavePiece.KIND_ROOM)
			{
				GZ_CaveOutlet outlet = new GZ_CaveOutlet();
				outlet.m_iIndex = f[1].ToInt();
				outlet.m_vFloor = GZ_CavePlace.FromBlender(f[2].ToFloat(), f[3].ToFloat(), f[4].ToFloat());
				outlet.m_vOut = GZ_CavePlace.HeadingOfAzimuth(f[5].ToFloat());
				current.m_aOutlets.Insert(outlet);
			}
			else if (tag == "LINK" && f.Count() >= 11)
			{
				current = new GZ_CavePiece();
				current.m_iKind = GZ_CavePiece.KIND_LINK;
				current.m_sName = f[1];
				current.m_sPrefab = f[2];
				current.m_iNumber = f[3].ToInt();
				current.m_sVariant = f[4];
				current.m_fBend = f[5].ToFloat();
				current.m_sClasses = f[6];
				float centre = f[7].ToFloat();
				float width = f[8].ToFloat();
				current.m_fX0 = centre - width * 0.5;
				current.m_fX1 = centre + width * 0.5;
				current.m_fZ0 = f[9].ToFloat();
				current.m_fZ1 = f[10].ToFloat();
				m_aPieces.Insert(current);
			}
			else if (tag == "PLUG" && f.Count() >= 4)
			{
				current = new GZ_CavePiece();
				current.m_iKind = GZ_CavePiece.KIND_PLUG;
				current.m_sName = f[1];
				current.m_sPrefab = f[2];
				current.m_sVariant = f[3];
				m_aPieces.Insert(current);
			}
			else if (tag == "MOUTH" && f.Count() >= 4)
			{
				// ring mouthpiece (2026-12-21): a link end A that sits on a room outlet, the far end B is a tunnel-kit ring (no chaining); classes = the ring class S, C, P
				current = new GZ_CavePiece();
				current.m_iKind = GZ_CavePiece.KIND_MOUTH;
				current.m_sName = f[1];
				current.m_sPrefab = f[2];
				current.m_sVariant = f[3];
				current.m_sClasses = f[3];
				m_aPieces.Insert(current);
			}
			else if (tag == "SOCK" && f.Count() >= 8 && current && current.m_iKind != GZ_CavePiece.KIND_ROOM)
			{
				GZ_CaveSock sock = new GZ_CaveSock();
				sock.m_sId = f[1];
				sock.m_vPos = GZ_CavePlace.FromBlender(f[2].ToFloat(), f[3].ToFloat(), f[4].ToFloat());
				sock.m_vInto = GZ_CavePlace.FromBlender(f[5].ToFloat(), f[6].ToFloat(), f[7].ToFloat());
				current.m_aSocks.Insert(sock);
			}
		}

		file.Close();
		int usable = 0;
		foreach (GZ_CavePiece piece : m_aPieces)
		{
			piece.m_bHasPrefab = false;
			if (piece.m_sPrefab.IsEmpty())
				continue;

			Resource resource = Resource.Load(piece.m_sPrefab);
			if (resource && resource.IsValid())
			{
				piece.m_bHasPrefab = true;
				usable++;
			}
		}

		Print(string.Format("GZ_CaveCatalog: %1 pieces read, %2 of them with a prefab in the addon", m_aPieces.Count(), usable));
		return !m_aPieces.IsEmpty();
	}
}
#endif
