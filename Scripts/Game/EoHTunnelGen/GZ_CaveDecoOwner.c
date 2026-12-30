#ifdef WORKBENCH
//! Whose decoration is it: the entities of GZ Cave Decorate are named GZD_<owner>_<number>, the owner is the place of the cave
//! piece in decimetres. Deleting a cave piece in the editor takes its decorations along (user 2026-12-29). Called by
//! GZ_TunnelExposureComponent._WB_OnDelete, inside the editor's delete action, so one undo brings all of it back.
//! A piece that was moved after decorating no longer matches: "Remove leftover decorations" in GZ Cave Decorate finds those
class GZ_CaveDecoOwner
{
	static const string PREFIX = "GZD_";		// the same in GZ_CaveDecoPlugin
	static const float AROUND = 2;		// metres around the piece's bounds to look

	protected string m_sName;
	protected ref array<IEntity> m_aFound = {};

	//------------------------------------------------------------------------------------------------
	static string Of(notnull IEntity piece)
	{
		vector origin = piece.GetOrigin();
		int ix = Math.Round(origin[0] * 10);
		int iy = Math.Round(origin[1] * 10);
		int iz = Math.Round(origin[2] * 10);
		return ix.ToString() + "_" + iy.ToString() + "_" + iz.ToString();
	}

	//------------------------------------------------------------------------------------------------
	static void Deleted(notnull WorldEditorAPI api, notnull IEntity piece)
	{
		GZ_CaveDecoOwner owner = new GZ_CaveDecoOwner();
		owner.Remove(api, piece);
	}

	//------------------------------------------------------------------------------------------------
	protected void Remove(WorldEditorAPI api, IEntity piece)
	{
		m_sName = PREFIX + Of(piece) + "_";
		vector mins, maxs;
		piece.GetWorldBounds(mins, maxs);
		vector more = Vector(AROUND, AROUND, AROUND);
		piece.GetWorld().QueryEntitiesByAABB(mins - more, maxs + more, Found);

		// the sources first: nothing is deleted while the found entities are still being read
		array<IEntitySource> doomed = {};
		foreach (IEntity part : m_aFound)
		{
			IEntitySource src = api.EntityToSource(part);
			if (src && !doomed.Contains(src) && !IsSelected(api, src))
				doomed.Insert(src);
		}

		m_aFound.Clear();
		if (doomed.IsEmpty())
			return;

		foreach (IEntitySource gone : doomed)
		{
			api.DeleteEntity(gone);
		}

		Print(string.Format("GZ_CaveDeco: cave piece deleted, %1 decorations with it", doomed.Count()));
	}

	//------------------------------------------------------------------------------------------------
	protected bool Found(IEntity entity)
	{
		if (!entity.GetParent() && entity.GetName().IndexOf(m_sName) == 0)
			m_aFound.Insert(entity);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! A selected decoration is deleted by the editor itself: never twice
	protected static bool IsSelected(WorldEditorAPI api, IEntitySource src)
	{
		for (int i = api.GetSelectedEntitiesCount() - 1; i >= 0; i--)
		{
			if (api.GetSelectedEntity(i) == src)
				return true;
		}

		return false;
	}
}
#endif
