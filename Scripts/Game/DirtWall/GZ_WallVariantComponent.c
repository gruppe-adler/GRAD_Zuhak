[ComponentEditorProps(category: "GameScripted/Structures", description: "Gives copies of the same wall piece different surfaces, so a row of them does not repeat")]
class GZ_WallVariantComponentClass : ScriptComponentClass
{
	[Attribute("", UIWidgets.ResourceNamePicker, "Material on the model that is replaced", "emat")]
	ResourceName m_sMaterial;

	[Attribute("", UIWidgets.ResourceAssignArray, "Other versions of that material. The model's own one is version 0, these are 1, 2, 3 ...", "emat")]
	ref array<ResourceName> m_aVersions;

	[Attribute("4.5", UIWidgets.EditBox, "Copies of the same piece closer than this (metres) get another version, as far as there are enough", "0 50 0.1")]
	float m_fApart;
}

//------------------------------------------------------------------------------------------------
//! Only looks, only local: every machine picks for itself, nothing is replicated and nothing is saved.
//! The first choice comes from the position. When a copy of the same piece nearby has that version already, another one is
//! taken: a free one, or else the one whose nearest copy is farthest away.
class GZ_WallVariantComponent : ScriptComponent
{
	[Attribute("-1", UIWidgets.EditBox, "Version of this wall: -1 = picked automatically, 0 = the model's own material, 1 and up = the other versions", "-1 9 1", category: "Wall")]
	protected int m_iFixedVersion;

	protected static const float CELL = 16; // metres; the search looks at the cells around, so m_fApart must stay below this
	protected static ref map<int, ref array<GZ_WallVariantComponent>> s_mEditCells = new map<int, ref array<GZ_WallVariantComponent>>();
	protected static ref map<int, ref array<GZ_WallVariantComponent>> s_mPlayCells = new map<int, ref array<GZ_WallVariantComponent>>();

	protected int m_iVersion = -1;
	protected int m_iCell;
	protected bool m_bListed;
	protected bool m_bPlayListed;

	//------------------------------------------------------------------------------------------------
	//! Empties the play-world grid without touching Edit-mode entries or freed components
	static void ForgetWorld()
	{
		if (s_mPlayCells)
			s_mPlayCells.Clear();
	}

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);

		if (System.IsConsoleApp())
			return; // dedicated server: nobody to see it

		SetEventMask(owner, EntityEvent.INIT);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnInit(IEntity owner)
	{
		Pick(owner);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		Unlist();
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected static int CellKey(int x, int z)
	{
		return x * 8192 + z;
	}

	//------------------------------------------------------------------------------------------------
	protected static map<int, ref array<GZ_WallVariantComponent>> CellsFor(bool inPlay)
	{
		if (inPlay)
			return s_mPlayCells;

		return s_mEditCells;
	}

	//------------------------------------------------------------------------------------------------
	protected void Unlist()
	{
		if (!m_bListed)
			return;

		m_bListed = false;
		map<int, ref array<GZ_WallVariantComponent>> grid = CellsFor(m_bPlayListed);
		array<GZ_WallVariantComponent> cell = grid.Get(m_iCell);
		if (cell)
		{
			cell.RemoveItem(this);
			if (cell.IsEmpty())
				grid.Remove(m_iCell);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Pick(IEntity owner)
	{
		GZ_WallVariantComponentClass data = GZ_WallVariantComponentClass.Cast(GetComponentData(owner));
		if (!data || !data.m_aVersions || data.m_aVersions.IsEmpty())
			return;

		bool inPlay = GZ_Play.In(owner);
		vector position = owner.GetOrigin();
		int cellX = Math.Floor(position[0] / CELL);
		int cellZ = Math.Floor(position[2] / CELL);
		int count = data.m_aVersions.Count() + 1;

		int version = m_iFixedVersion;
		if (version < 0 || version >= count)
			version = Choose(data, owner, position, cellX, cellZ, count, inPlay);

		Unlist();
		m_iCell = CellKey(cellX, cellZ);
		m_bPlayListed = inPlay;
		map<int, ref array<GZ_WallVariantComponent>> grid = CellsFor(inPlay);
		array<GZ_WallVariantComponent> cell = grid.Get(m_iCell);
		if (!cell)
		{
			cell = {};
			grid.Set(m_iCell, cell);
		}

		cell.Insert(this);
		m_bListed = true;

		if (version == m_iVersion || (version == 0 && m_iVersion < 0))
		{
			m_iVersion = version;
			return;
		}

		m_iVersion = version;
		Apply(data, owner);
	}

	//------------------------------------------------------------------------------------------------
	protected int Choose(notnull GZ_WallVariantComponentClass data, IEntity owner, vector position, int cellX, int cellZ, int count, bool inPlay)
	{
		// distance to the nearest copy of this piece, for each version
		array<float> nearest = {};
		for (int i = 0; i < count; i++)
		{
			nearest.Insert(data.m_fApart);
		}

		map<int, ref array<GZ_WallVariantComponent>> grid = CellsFor(inPlay);
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				int key = CellKey(cellX + dx, cellZ + dz);
				array<GZ_WallVariantComponent> cell = grid.Get(key);
				if (!cell)
					continue;

				for (int j = cell.Count() - 1; j >= 0; j--)
				{
					GZ_WallVariantComponent other = cell[j];
					if (!other)
					{
						cell.Remove(j);
						continue;
					}

					if (other == this || other.m_iVersion < 0 || other.m_iVersion >= count)
						continue;

					IEntity wall = other.GetOwner();
					if (!wall)
					{
						cell.Remove(j);
						continue;
					}

					if (wall.GetWorld() != owner.GetWorld())
						continue;

					GZ_WallVariantComponentClass otherData = GZ_WallVariantComponentClass.Cast(other.GetComponentData(wall));
					if (!otherData || otherData.m_sMaterial != data.m_sMaterial)
						continue;

					float distance = vector.Distance(wall.GetOrigin(), position);
					if (distance < nearest[other.m_iVersion])
						nearest[other.m_iVersion] = distance;
				}

				if (cell.IsEmpty())
					grid.Remove(key);
			}
		}

		// what it has stays, as long as no copy nearby has the same (a wall that is being moved in the editor does not flicker)
		if (m_iVersion >= 0 && m_iVersion < count && nearest[m_iVersion] >= data.m_fApart)
			return m_iVersion;

		int stepX = Math.Floor(position[0] * 7.3);
		int stepZ = Math.Floor(position[2] * 7.3);
		int first = Math.AbsInt(stepX * 31 + stepZ * 17) % count;
		int best = first;
		for (int k = 1; k < count; k++)
		{
			int candidate = (first + k) % count;
			if (nearest[candidate] > nearest[best])
				best = candidate;
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	protected void Apply(notnull GZ_WallVariantComponentClass data, IEntity owner)
	{
		VObject mesh = owner.GetVObject();
		if (!mesh)
			return;

		string remap;
		if (m_iVersion > 0)
		{
			string wanted = data.m_sMaterial.GetPath(); // without the GUID: the names may come with or without it
			wanted.ToLower();
			string materials[256];
			int count = mesh.GetMaterials(materials);
			for (int i = 0; i < count; i++)
			{
				string name = materials[i];
				name.ToLower();
				if (!wanted.IsEmpty() && name.Contains(wanted))
				{
					remap = string.Format("$remap '%1' '%2';", materials[i], data.m_aVersions[m_iVersion - 1]);
					break;
				}
			}

			if (remap.IsEmpty())
				return; // a damaged state is showing, it has its own material
		}

		owner.SetObject(mesh, remap);
	}

#ifdef WORKBENCH
	//------------------------------------------------------------------------------------------------
	override void _WB_SetTransform(IEntity owner, inout vector mat[4], IEntitySource src)
	{
		super._WB_SetTransform(owner, mat, src);
		Pick(owner);
	}

	//------------------------------------------------------------------------------------------------
	override bool _WB_OnKeyChanged(IEntity owner, BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (key == "m_iFixedVersion")
			Pick(owner);

		return super._WB_OnKeyChanged(owner, src, key, ownerContainers, parent);
	}
#endif
}
