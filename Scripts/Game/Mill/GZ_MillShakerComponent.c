//! Shakes the feeding trough of a water mill: the turning stone knocks the clapper, the clapper jerks the trough, grain falls.
//! Sits on the entity of the trough, whose origin is where its rear end hangs. Only for the eye and ear, nothing goes over the network.
[ComponentEditorProps(category: "Shashpul/Mill", description: "Shakes the feeding trough and clapper of a water mill, with its clacking")]
class GZ_MillShakerComponentClass : ScriptComponentClass
{
}

class GZ_MillShakerComponent : ScriptComponent
{
	[Attribute("150", UIWidgets.Slider, "Knocks per minute, on average", "20 400 5")]
	protected float m_fKnocksPerMinute;

	[Attribute("0.6", UIWidgets.Slider, "How far a knock lifts the front end, degrees", "0 3 0.05")]
	protected float m_fLift;

	[Attribute("40", UIWidgets.Slider, "Beyond this distance from the camera (m) it hangs still and is silent", "5 100 5")]
	protected float m_fMaxDistance;

	[Attribute("", UIWidgets.ResourceNamePicker, "Sound project of the clacking. Empty = no sound", "acp")]
	protected ResourceName m_sSoundProject;

	[Attribute("SOUND_CLACK", UIWidgets.EditBox, "Sound event in it")]
	protected string m_sSoundEvent;

	protected static const float SETTLE = 13;		//!< [1/s] how fast a knock dies away
	protected static const float BOUNCE = 8;		//!< [1/s] bounces per second while it does

	protected vector m_vRest[4];
	protected float m_fSinceKnock = 10;
	protected float m_fNextKnock;
	protected float m_fStrength = 1;
	protected float m_fSide;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);

		if (System.IsConsoleApp() || !GetGame() || !GetGame().InPlayMode())
			return;

		owner.GetLocalTransform(m_vRest);
		owner.SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (timeSlice <= 0 || m_fKnocksPerMinute <= 0)
			return;

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		vector camera[4];
		world.GetCurrentCamera(camera);
		if (vector.DistanceSq(camera[3], owner.GetOrigin()) > m_fMaxDistance * m_fMaxDistance)
			return;

		m_fSinceKnock += timeSlice;
		m_fNextKnock -= timeSlice;
		if (m_fNextKnock <= 0)
			Knock(owner);

		// upwards only: below it the ropes hold it
		float fade = Math.Pow(2.71828, -SETTLE * m_fSinceKnock) * m_fStrength;
		float swing = Math.Cos(m_fSinceKnock * BOUNCE * Math.PI2 * 0.5);
		float lift = m_fLift * Math.DEG2RAD * fade * Math.AbsFloat(swing);
		float side = m_fLift * 0.5 * Math.DEG2RAD * fade * swing * m_fSide;

		// the trough points along +Z from its origin: a little up, a little to the side
		vector shaken[4];
		shaken[2] = (m_vRest[2] + m_vRest[1] * lift + m_vRest[0] * side).Normalized();
		shaken[0] = (m_vRest[1] * shaken[2]).Normalized();
		shaken[1] = (shaken[2] * shaken[0]).Normalized();
		shaken[3] = m_vRest[3];
		owner.SetLocalTransform(shaken);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	//! The stone is rough: no knock comes quite in time or is as hard as the last one
	protected void Knock(IEntity owner)
	{
		m_fNextKnock = 60 / m_fKnocksPerMinute * Math.RandomFloat(0.7, 1.3);
		m_fSinceKnock = 0;
		m_fStrength = Math.RandomFloat(0.45, 1);
		m_fSide = Math.RandomFloat(-1, 1);

		if (m_sSoundProject.IsEmpty() || m_sSoundEvent.IsEmpty())
			return;

		vector transform[4];
		owner.GetWorldTransform(transform);
		AudioSystem.PlayEvent(m_sSoundProject, m_sSoundEvent, transform);
	}
}
