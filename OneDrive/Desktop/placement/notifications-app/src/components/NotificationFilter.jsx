import React from 'react';
import {
  Box,
  Button,
  TextField,
  Grid
} from '@mui/material';

const NotificationFilter = ({
  onFilterChange,
  onLimitChange,
  onShowPriorityOnly,
  showPriorityOnly,
  limit
}) => {
  return (
    <Box sx={{ mb: 3, p: 2, backgroundColor: '#f9f9f9', borderRadius: 2 }}>
      <Grid container spacing={2}>
        <Grid item xs={12} sm={6} md={3}>
          <TextField
            label="Search notifications"
            placeholder="Search by title..."
            fullWidth
            onChange={(e) => onFilterChange(e.target.value)}
            variant="outlined"
            size="small"
          />
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <TextField
            label="Show Top N"
            type="number"
            value={limit}
            onChange={(e) => onLimitChange(parseInt(e.target.value) || 0)}
            fullWidth
            variant="outlined"
            size="small"
            inputProps={{ min: 0 }}
          />
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Button
            variant={showPriorityOnly ? 'contained' : 'outlined'}
            fullWidth
            onClick={onShowPriorityOnly}
          >
            {showPriorityOnly ? 'Show All' : 'Priority Only'}
          </Button>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Button
            variant="outlined"
            fullWidth
            onClick={() => {
              onFilterChange('');
              onLimitChange(0);
              onShowPriorityOnly();
            }}
          >
            Reset Filters
          </Button>
        </Grid>
      </Grid>
    </Box>
  );
};

export default NotificationFilter;
