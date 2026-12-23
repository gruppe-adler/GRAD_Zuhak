#ifdef WORKBENCH
//! Deleting a K_Shaft in the editor takes the shaft over it along (user 2026-12-23): the segments, the collar and the head
//! that the snap tool put there (GZ_TunnelSnapTool.ExtendKarezShaftToSurface). They carry no link to their K_Shaft, so they
//! are found by where they stand: upright over its opening. Called by GZ_TunnelExposureComponent._WB_OnDelete, inside the
//! editor's delete action, so one undo brings all of it back
class GZ_KarezShaft
{
	static const string GALLERY = "Prefabs/Tunnels/Karez/K_Shaft.et";
	static const string PARTS = "Prefabs/Tunnels/Karez/Karez_Shaft";		// _Seg_2, _Seg_4, _Collar, _Collar_17, _Collar_25, _Head
	static const vector OPENING = "0 0 2";		// the shaft's axis in the K_Shaft piece, as in ExtendKarezShaftToSurface
	static const float OFF_AXIS = 0.3;			// metres a part may stand off that axis
	static const float LOWEST = 2.3;			// the first segment stands 2.5 m over the gallery's floor
	static const float OVER_GROUND = 3;			// how far over the terrain to look

	protected vector m_vAt;
	protected ref array<IEntity> m_aFound = {};

	//------------------------------------------------------------------------------------------------
	static void Deleted(WorldEditorAPI api, IEntity gallery)
	{
		if (!IsPrefab(gallery, GALLERY))
			return;

		GZ_KarezShaft shaft = new GZ_KarezShaft();
		shaft.Remove(api, gallery);
	}

	//------------------------------------------------------------------------------------------------
	protected void Remove(WorldEditorAPI api, IEntity gallery)
	{
		m_vAt = gallery.CoordToParent(OPENING);
		float surfaceY;
		if (!api.TryGetTerrainSurfaceY(m_vAt[0], m_vAt[2], surfaceY))
			return;

		vector lowest = m_vAt + Vector(-OFF_AXIS, LOWEST, -OFF_AXIS);
		vector highest = Vector(m_vAt[0] + OFF_AXIS, surfaceY + OVER_GROUND, m_vAt[2] + OFF_AXIS);
		if (highest[1] <= lowest[1])
			return;

		gallery.GetWorld().QueryEntitiesByAABB(lowest, highest, Found);

		// the sources first: nothing is deleted while the found entities are still being read
		array<IEntitySource> doomed = {};
		foreach (IEntity part : m_aFound)
		{
			IEntitySource src = api.EntityToSource(part);
			if (src && !doomed.Contains(src) && !IsSelected(api, src))
				doomed.Insert(src);
		}

		m_aFound.Clear();
		foreach (IEntitySource gone : doomed)
		{
			api.DeleteEntity(gone);
		}

		Print(string.Format("GZ karez: K_Shaft deleted, %1 shaft piece(s) over it with it", doomed.Count()));
	}

	//------------------------------------------------------------------------------------------------
	protected bool Found(IEntity entity)
	{
		if (entity.GetParent() || !IsPrefab(entity, PARTS))
			return true;

		vector off = entity.GetOrigin() - m_vAt;
		if (Math.AbsFloat(off[0]) <= OFF_AXIS && Math.AbsFloat(off[2]) <= OFF_AXIS && off[1] >= LOWEST)
			m_aFound.Insert(entity);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! A selected part is deleted by the editor itself: never twice
	protected static bool IsSelected(WorldEditorAPI api, IEntitySource src)
	{
		for (int i = api.GetSelectedEntitiesCount() - 1; i >= 0; i--)
		{
			if (api.GetSelectedEntity(i) == src)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected static bool IsPrefab(IEntity entity, string path)
	{
		EntityPrefabData data = entity.GetPrefabData();
		return data && data.GetPrefabName().Contains(path);
	}
}
#endif
