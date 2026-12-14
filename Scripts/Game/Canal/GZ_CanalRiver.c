#ifdef WORKBENCH
//! The canal's water in the editor: a polyline named NAME... with a river on it. Laid by the canal tool
//! (GZ_CanalWater), cut here when a piece is deleted (GZ_CanalPieceComponent)
class GZ_CanalRiver
{
	static const string NAME = "GZ_CanalWater_";
	static const ResourceName RIVER = "{DBFC6B2C12D5ED5A}PrefabLibrary/DefaultLibrary/Generators/Water/River/R_RiverMedium_01.et";
	static const ResourceName MATERIAL = "{18FB447FA0C7B8BB}Terrains/Common/Water/River/IrrigationWater.emat";
	protected static const float ON_PIECE = 0.1;	// a stretch whose middle is this close to a piece's centre line is its water
	protected static const int KEEP_MS = 1000;		// deleting many pieces at once looks through the world only once

	protected static ref array<EntityID> s_aShapes = {};
	protected static int s_iLooked;

	//------------------------------------------------------------------------------------------------
	//! A river along the points (world). Returns its polyline
	static IEntitySource Lay(WorldEditorAPI api, notnull array<vector> line, float width, ResourceName material, bool reversed, int layer)
	{
		vector origin = line[0];
		string name = string.Format("%1%2_%3", NAME, System.GetTickCount(), Math.RandomInt(0, 1000000));
		IEntitySource shape = api.CreateEntity("PolylineShapeEntity", name, layer, null, origin, vector.Zero);
		if (!shape)
		{
			Print("GZ_CanalRiver: could not create the water's polyline", LogLevel.WARNING);
			return null;
		}

		foreach (int i, vector point : line)
		{
			api.CreateObjectArrayVariableMember(shape, null, "Points", "ShapePoint", i);
			if (i == 0)
				continue;

			vector local = point - origin;
			api.SetVariableValue(shape, { new ContainerIdPathEntry("Points", i) }, "Position", string.Format("%1 %2 %3", local[0], local[1], local[2]));
		}

		IEntity entity = api.SourceToEntity(shape);
		if (entity)
			s_aShapes.Insert(entity.GetID());

		IEntitySource river = api.CreateEntity(RIVER, string.Empty, layer, shape, vector.Zero, vector.Zero);
		if (!river)
		{
			Print("GZ_CanalRiver: could not create the river - " + RIVER, LogLevel.WARNING);
			return shape;
		}

		api.SetVariableValue(river, null, "Width", width.ToString());
		api.SetVariableValue(river, null, "SplineOffsetUp", "0");
		api.SetVariableValue(river, null, "Material", material);
		if (reversed)
			api.SetVariableValue(river, null, "ReverseFlow", "1");

		string guid = "7";
		for (int d = 0; d < 15; d++)
		{
			guid += string.Format("%1", Math.RandomInt(0, 10));
		}

		api.SetVariableValue(river, null, "GUID", guid);
		return shape;
	}

	//------------------------------------------------------------------------------------------------
	//! All canal water polylines in the world
	protected static void Find(WorldEditorAPI api, notnull array<IEntitySource> found)
	{
		int now = System.GetTickCount();
		if (s_iLooked == 0 || now - s_iLooked > KEEP_MS)
		{
			s_aShapes.Clear();
			int count = api.GetEditorEntityCount();
			for (int i = 0; i < count; i++)
			{
				IEntitySource src = api.GetEditorEntity(i);
				if (!src || !src.GetName().StartsWith(NAME))
					continue;

				IEntity entity = api.SourceToEntity(src);
				if (entity)
					s_aShapes.Insert(entity.GetID());
			}
		}

		foreach (EntityID id : s_aShapes)
		{
			// gone ones resolve to nothing
			IEntity standing = api.GetWorld().FindEntityByID(id);
			if (!standing)
				continue;

			IEntitySource shape = api.EntityToSource(standing);
			if (shape)
				found.Insert(shape);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The editor deletes a selected water itself: deleting it from here as well is not safe
	protected static bool IsSelected(WorldEditorAPI api, IEntitySource shape)
	{
		for (int i = api.GetSelectedEntitiesCount() - 1; i >= 0; i--)
		{
			IEntitySource selected = api.GetSelectedEntity(i);
			if (selected && (selected == shape || selected.GetParent() == shape))
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Metres, flat, from a point to the line
	protected static float Off(vector at, notnull array<vector> line)
	{
		float best = 1000000;	// not float.INFINITY: the engine asserts on it in Math.Min, which crashes Workbench
		for (int i = 0; i < line.Count() - 1; i++)
		{
			vector from = line[i];
			vector along = line[i + 1] - from;
			float length = along[0] * along[0] + along[2] * along[2];
			float share = 0;
			if (length > 0)
				share = Math.Clamp(((at[0] - from[0]) * along[0] + (at[2] - from[2]) * along[2]) / length, 0, 1);

			vector nearest = from + along * share;
			best = Math.Min(best, vector.DistanceXZ(at, nearest));
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! Takes away the water over one piece and nothing else: a river that runs over it is cut into what comes before
	//! and what comes after. mat: the piece's transform, centres: its centre lines in its own space
	static void Cut(WorldEditorAPI api, vector mat[4], notnull array<ref array<vector>> centres)
	{
		array<IEntitySource> shapes = {};
		Find(api, shapes);
		foreach (IEntitySource shape : shapes)
		{
			IEntity entity = api.SourceToEntity(shape);
			BaseContainerList points = shape.GetObjectArray("Points");
			if (!entity || !points || points.Count() < 2 || IsSelected(api, shape))
				continue;

			vector origin = entity.GetOrigin();
			array<vector> line = {};
			for (int p = 0; p < points.Count(); p++)
			{
				vector position;
				points.Get(p).Get("Position", position);
				line.Insert(origin + position);
			}

			array<bool> over = {};
			bool any = false;
			for (int s = 0; s < line.Count() - 1; s++)
			{
				vector offset = (line[s] + line[s + 1]) * 0.5 - mat[3];
				vector local = Vector(vector.Dot(offset, mat[0]), vector.Dot(offset, mat[1]), vector.Dot(offset, mat[2]));
				bool on = false;
				if (Math.AbsFloat(local[1]) < 0.4)
				{
					foreach (array<vector> centre : centres)
					{
						if (Off(local, centre) < ON_PIECE)
							on = true;
					}
				}

				over.Insert(on);
				any = any || on;
			}

			if (!any)
				continue;

			float width = 0.32;
			ResourceName material = MATERIAL;
			bool reversed = false;
			for (int c = shape.GetNumChildren() - 1; c >= 0; c--)
			{
				IEntitySource river = shape.GetChild(c).ToEntitySource();
				river.Get("Width", width);
				river.Get("Material", material);
				river.Get("ReverseFlow", reversed);
				api.DeleteEntity(river);
			}

			int layer = shape.GetLayerID();
			api.DeleteEntity(shape);

			array<vector> rest = {};
			for (int k = 0; k < over.Count(); k++)
			{
				if (!over[k])
				{
					if (rest.IsEmpty())
						rest.Insert(line[k]);

					rest.Insert(line[k + 1]);
					continue;
				}

				if (!rest.IsEmpty())
					Lay(api, rest, width, material, reversed, layer);

				rest.Clear();
			}

			if (!rest.IsEmpty())
				Lay(api, rest, width, material, reversed, layer);
		}

		s_iLooked = System.GetTickCount();
	}
}
#endif
