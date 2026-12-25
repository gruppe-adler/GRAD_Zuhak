//------------------------------------------------------------------------------------------------
//! Door action of the flap over a latrine's emptying port. Offered only to somebody standing outside, behind the latrine:
//! the squatting floor is right above the port and the prompt would otherwise reach through the wall.
//! The side is read from the fixed frame (the parent), not from the leaf, which turns. Local +Z of the frame looks outside.
class GZ_LatrineFlapUserAction : SCR_DoorUserAction
{
	//------------------------------------------------------------------------------------------------
	protected bool IsUserOutside(IEntity user)
	{
		IEntity flap = GetOwner();
		if (!user || !flap)
			return false;

		IEntity frame = flap.GetParent();
		if (!frame)
			return true;

		vector local = frame.CoordToLocal(user.GetOrigin());
		return local[2] > 0;
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBeShownScript(IEntity user)
	{
		return IsUserOutside(user) && super.CanBeShownScript(user);
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBePerformedScript(IEntity user)
	{
		return IsUserOutside(user) && super.CanBePerformedScript(user);
	}
}
