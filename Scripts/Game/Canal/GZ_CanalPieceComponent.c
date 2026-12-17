[ComponentEditorProps(category: "GRAD/Canal", description: "A piece of the irrigation canal: deleting it in the editor takes the water over it away")]
class GZ_CanalPieceComponentClass : ScriptComponentClass
{
}

//! On every prefab of the canal kit (written by Docs/blender/irrigation/canal_install.py). Does nothing in the game
class GZ_CanalPieceComponent : ScriptComponent
{
	[Attribute("0", UIWidgets.EditBox, "Shape of the piece's water: 0 one channel, 1 T junction, 2 start or end")]
	protected int m_iShape;

	[Attribute("0", UIWidgets.EditBox, "Degrees a channel turns the way the water runs, right positive")]
	protected float m_fTurn;

	[Attribute("1", UIWidgets.EditBox, "Length of a straight channel piece, metres")]
	protected float m_fLength;

	[Attribute("0", UIWidgets.EditBox, "Water turned round, a bit per arm (T junction: 3 arms). Set with PageUp/PageDown in the canal tool")]
	protected int m_iTurned;

	[Attribute("0", UIWidgets.CheckBox, "Click after editing the terrain: every piece joined to this one goes back on the ground, its water is laid again. Each click does it, ticking or unticking. Runs when the mouse next moves over the view with the GZ tool active")]
	protected bool m_bReseatCanal;

	[Attribute("0", UIWidgets.CheckBox, "Click: the same for every canal in the world (pieces raised or lowered by hand go back on the ground too). Each click does it. Runs when the mouse next moves over the view with the GZ tool active")]
	protected bool m_bReseatAllCanals;

#ifdef WORKBENCH
	//------------------------------------------------------------------------------------------------
	//! The centre lines of the piece's water, in its own space (as GZ_CanalKit has the ends)
	protected void CentreLines(notnull array<ref array<vector>> lines)
	{
		array<vector> main = {};
		if (m_iShape == 1)
		{
			main.Insert("0 0 0");
			main.Insert("0 0 2");
			array<vector> branch = {};
			branch.Insert("0 0 1");
			branch.Insert("1 0 1");
			lines.Insert(branch);
		}
		else if (m_iShape == 2)
		{
			main.Insert("0 0 0");
			main.Insert("0 0 1.2");
		}
		else
		{
			// an arc of 1 m, or a straight
			for (int i = 0; i <= 4; i++)
			{
				float share = i * 0.25;
				float turned = m_fTurn * share * Math.DEG2RAD;
				if (Math.AbsFloat(turned) < 0.001)
					main.Insert(Vector(0, 0, share * m_fLength));
				else
					main.Insert(Vector((1 - Math.Cos(turned)) / turned * share, 0, Math.Sin(turned) / turned * share));
			}
		}

		lines.Insert(main);
	}

	//------------------------------------------------------------------------------------------------
	//! The re-seat boxes are used as buttons: every click counts. Nothing is changed from here: a write to this piece
	//! re-creates its components, and the editor cannot delete the one that is running (Workbench then crashes). The GZ
	//! tool does the work on its next mouse or key event
	override bool _WB_OnKeyChanged(IEntity owner, BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		super._WB_OnKeyChanged(owner, src, key, ownerContainers, parent);
		bool everything = key == "m_bReseatAllCanals";
		if (!everything && key != "m_bReseatCanal")
			return false;

		GenericEntity generic = GenericEntity.Cast(owner);
		if (!generic)
			return false;

		WorldEditorAPI api = generic._WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring())
			return false;

		IEntitySource source = api.EntityToSource(owner);
		if (!source)
			return false;

		GZ_CanalNet.Ask(source, everything);
		Print("GZ canal: re-seat asked for. It runs when the mouse next moves over the view with the GZ tool active");
		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Part of the editor's delete action, so one undo brings back the piece and its water
	override void _WB_OnDelete(IEntity owner, IEntitySource src)
	{
		super._WB_OnDelete(owner, src);
		GenericEntity generic = GenericEntity.Cast(owner);
		if (!generic || !src)
			return;

		WorldEditorAPI api = generic._WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring() || !api.IsDoingEditAction())
			return;

		vector mat[4];
		owner.GetWorldTransform(mat);
		array<ref array<vector>> lines = {};
		CentreLines(lines);
		GZ_CanalRiver.Cut(api, mat, lines);
	}
#endif
}
