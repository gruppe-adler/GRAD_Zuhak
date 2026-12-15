//! Interactive ground-floor trapdoor linking an Afghan house interior to an underground TT_ cellar/tunnel.
//! Hinges smoothly around a local horizontal edge axis (m_vHingeAxis) on server & clients via RplProp.
[ComponentEditorProps(category: "EoH/Tunnels", description: "Interactive hinged trapdoor lid")]
class GZ_TrapdoorComponentClass : ScriptComponentClass
{
}

class GZ_TrapdoorComponent : ScriptComponent
{
	[Attribute("0", UIWidgets.CheckBox, "Start open at mission start")]
	protected bool m_bStartOpened;

	[Attribute("98", UIWidgets.Slider, "Open swing angle in degrees", "10 135 1")]
	protected float m_fOpenAngleDeg;

	[Attribute("2.6", UIWidgets.Slider, "Angular speed (rad/s)", "0.5 10 0.1")]
	protected float m_fSpeedRad;

	[Attribute("1 0 0", UIWidgets.EditBox, "Local hinge axis (unit vector in entity space)")]
	protected vector m_vHingeAxis;

	[RplProp(onRplName: "OnStateChanged")]
	protected bool m_bOpened;

	protected bool m_bInitialized;
	protected float m_fCurAngleRad;
	protected float m_fTargetAngleRad;
	protected vector m_vClosedPos;
	protected vector m_vClosedRot[3];

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (!GetGame() || !GetGame().InPlayMode())
			return;

		vector mat[4];
		owner.GetLocalTransform(mat);
		m_vClosedRot[0] = mat[0];
		m_vClosedRot[1] = mat[1];
		m_vClosedRot[2] = mat[2];
		m_vClosedPos = mat[3];
		m_bInitialized = true;

		m_bOpened = m_bStartOpened;
		if (m_bOpened)
			m_fTargetAngleRad = m_fOpenAngleDeg * Math.DEG2RAD;
		else
			m_fTargetAngleRad = 0.0;

		m_fCurAngleRad = m_fTargetAngleRad;
		ApplyAngle(owner, m_fCurAngleRad);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	bool IsOpened()
	{
		return m_bOpened;
	}

	//------------------------------------------------------------------------------------------------
	void Toggle(IEntity owner)
	{
		if (!owner)
			return;

		RplComponent rpl = RplComponent.Cast(owner.FindComponent(RplComponent));
		if (rpl && rpl.IsProxy())
			return;

		m_bOpened = !m_bOpened;
		Replication.BumpMe();
		OnStateChanged();
	}

	//------------------------------------------------------------------------------------------------
	protected void OnStateChanged()
	{
		if (m_bOpened)
			m_fTargetAngleRad = m_fOpenAngleDeg * Math.DEG2RAD;
		else
			m_fTargetAngleRad = 0.0;

		IEntity owner = GetOwner();
		if (owner)
			Activate(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected static vector Cross(vector a, vector b)
	{
		return Vector(a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]);
	}

	//------------------------------------------------------------------------------------------------
	protected static vector RotateAroundAxis(vector v, vector axis, float c, float sn)
	{
		return v * c + Cross(axis, v) * sn + axis * (vector.Dot(axis, v) * (1.0 - c));
	}

	//------------------------------------------------------------------------------------------------
	protected void ApplyAngle(IEntity owner, float angleRad)
	{
		if (!owner || !m_bInitialized)
			return;

		vector axis = m_vHingeAxis;
		if (axis.Length() < 0.001)
			axis = Vector(1, 0, 0);
		else
			axis.Normalize();

		vector hingeAxis = m_vClosedRot[0] * axis[0] + m_vClosedRot[1] * axis[1] + m_vClosedRot[2] * axis[2];
		if (hingeAxis.Length() < 0.001)
			hingeAxis = Vector(1, 0, 0);
		else
			hingeAxis.Normalize();

		float c = Math.Cos(angleRad);
		float sn = Math.Sin(angleRad);

		vector localMat[4];
		localMat[0] = RotateAroundAxis(m_vClosedRot[0], hingeAxis, c, sn);
		localMat[1] = RotateAroundAxis(m_vClosedRot[1], hingeAxis, c, sn);
		localMat[2] = RotateAroundAxis(m_vClosedRot[2], hingeAxis, c, sn);
		localMat[3] = m_vClosedPos;
		owner.SetLocalTransform(localMat);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		float diff = m_fTargetAngleRad - m_fCurAngleRad;
		if (Math.AbsFloat(diff) < 0.002)
		{
			if (m_fCurAngleRad != m_fTargetAngleRad)
			{
				m_fCurAngleRad = m_fTargetAngleRad;
				ApplyAngle(owner, m_fCurAngleRad);
			}
			return;
		}

		float step = m_fSpeedRad * timeSlice;
		if (Math.AbsFloat(diff) <= step)
			m_fCurAngleRad = m_fTargetAngleRad;
		else if (diff > 0)
			m_fCurAngleRad += step;
		else
			m_fCurAngleRad -= step;

		ApplyAngle(owner, m_fCurAngleRad);
	}
}

class GZ_TrapdoorUserAction : SCR_ScriptedUserAction
{
	protected GZ_TrapdoorComponent m_Trapdoor;

	//------------------------------------------------------------------------------------------------
	override void Init(IEntity pOwnerEntity, GenericComponent pManagerComponent)
	{
		m_Trapdoor = GZ_TrapdoorComponent.Cast(pOwnerEntity.FindComponent(GZ_TrapdoorComponent));
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBeShownScript(IEntity user)
	{
		return m_Trapdoor != null && super.CanBeShownScript(user);
	}

	//------------------------------------------------------------------------------------------------
	override bool GetActionNameScript(out string outName)
	{
		if (m_Trapdoor && m_Trapdoor.IsOpened())
			outName = "Close trapdoor";
		else
			outName = "Open trapdoor";

		return true;
	}

	//------------------------------------------------------------------------------------------------
	override void PerformAction(IEntity pOwnerEntity, IEntity pUserEntity)
	{
		if (m_Trapdoor)
			m_Trapdoor.Toggle(pOwnerEntity);
	}
}
